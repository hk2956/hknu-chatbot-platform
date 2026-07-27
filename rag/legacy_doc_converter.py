"""
첨부파일 텍스트 추출 (OCR 없음).

지원 포맷:
  HWP/HWPX → hwp5html → 텍스트 / PDF(weasyprint)
  PDF       → PyMuPDF 직접 추출 (텍스트 레이어만)
  HTML      → BeautifulSoup 텍스트 추출
  XLSX      → openpyxl (데이터 셀 직접 추출)
  XLS       → xlrd (레거시 포맷, xlrd 설치 필요)
  기타(이미지, Handysoft 등) → 빈 문자열
"""

import logging
import os
import re
import subprocess
import tempfile
import threading

import src.config as cfg

logger = logging.getLogger(__name__)

# 동시 HWP 변환 수 제한 — 과부하 방지
_hwp_semaphore = threading.Semaphore(cfg.HWP_WORKERS)

_HWP_EXTS  = {".hwp", ".hwpx"}
_PDF_EXT   = ".pdf"
_XLSX_EXTS = {".xlsx", ".xls"}


def supported_ext(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in (_HWP_EXTS | {_PDF_EXT} | _XLSX_EXTS)


def _file_header(path: str, n: int = 64) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read(n)
    except Exception:
        return b""


def _is_real_pdf(path: str) -> bool:
    return _file_header(path, 5).startswith(b"%PDF-")


def _is_html_file(path: str) -> bool:
    header = _file_header(path).decode("utf-8", errors="ignore").strip().lower()
    return header.startswith("<!doctype") or header.startswith("<html")


def _extract_html_text(path: str) -> str:
    try:
        from bs4 import BeautifulSoup
        with open(path, encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f, "html.parser")
        for tag in soup(["script", "style"]):
            tag.extract()
        return re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()
    except Exception:
        return ""


class DocumentConverter:

    def _extract_hwp(self, file_path: str) -> str:
        fname = os.path.basename(file_path)
        logger.info(f"HWP 변환: {fname}")
        try:
            import sys
            hwp5html_bin = os.path.join(os.path.dirname(sys.executable), "hwp5html")
            with _hwp_semaphore, tempfile.TemporaryDirectory() as tmp:
                subprocess.run(
                    [hwp5html_bin, "--output", tmp, file_path],
                    check=True, capture_output=True, timeout=cfg.HWP_TIMEOUT,
                )
                for entry in ["index.xhtml", "index.html"]:
                    html_path = os.path.join(tmp, entry)
                    if os.path.exists(html_path):
                        from bs4 import BeautifulSoup
                        with open(html_path, encoding="utf-8") as f:
                            soup = BeautifulSoup(f, "html.parser")
                        for tag in soup(["script", "style", "title"]):
                            tag.extract()
                        text = re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()
                        logger.info(f"HWP 완료: {fname} → {len(text)}자")
                        return text
        except subprocess.TimeoutExpired:
            logger.warning(f"HWP 변환 타임아웃 [{fname}]")
        except Exception as e:
            logger.warning(f"HWP 변환 실패 [{fname}]: {e}")
        return ""

    def _extract_pdf(self, file_path: str) -> str:
        fname = os.path.basename(file_path)

        if not _is_real_pdf(file_path):
            if _is_html_file(file_path):
                logger.info(f"PDF 위장 HTML: {fname}")
                return _extract_html_text(file_path)
            logger.warning(f"알 수 없는 포맷 스킵: {fname}")
            return ""

        file_size_mb = os.path.getsize(file_path) / 1024 / 1024
        logger.info(f"PDF 추출 (pdfplumber, {file_size_mb:.1f}MB): {fname}")
        try:
            import gc
            import pdfplumber
            parts = []
            with pdfplumber.open(file_path) as pdf:
                n_pages = len(pdf.pages)
                for page_num in range(n_pages):
                    page = pdf.pages[page_num]
                    page_parts = []
                    try:
                        tables = page.find_tables()
                        table_bboxes = [t.bbox for t in tables]

                        for table in tables:
                            rows = table.extract()
                            if not rows:
                                continue
                            has_content = any(
                                any(c is not None and str(c).strip() for c in row)
                                for row in rows
                            )
                            if not has_content:
                                continue
                            md_rows = []
                            for i, row in enumerate(rows):
                                cells = [str(c).strip().replace("\n", " ") if c is not None else "" for c in row]
                                md_rows.append("| " + " | ".join(cells) + " |")
                                if i == 0:
                                    md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                            page_parts.append("\n".join(md_rows))

                        if table_bboxes:
                            non_table = page
                            for bbox in table_bboxes:
                                non_table = non_table.filter(
                                    lambda obj, bb=bbox: not (
                                        obj.get("x0", 0) >= bb[0] and obj.get("x1", 0) <= bb[2]
                                        and obj.get("top", 0) >= bb[1] and obj.get("bottom", 0) <= bb[3]
                                    )
                                )
                            text = (non_table.extract_text() or "").strip()
                        else:
                            text = (page.extract_text() or "").strip()

                        cid_count = len(re.findall(r'\(cid:\d+\)', text))
                        has_cid = cid_count > 5 or (len(text) > 0 and cid_count / max(len(text), 1) > 0.05)
                        if text and not has_cid:
                            page_parts.insert(0, text)
                    finally:
                        # 페이지 객체 즉시 해제 — 대용량 PDF 메모리 누수 방지
                        page.flush_cache()
                        del page
                        if page_num % 10 == 0:
                            gc.collect()

                    if page_parts:
                        parts.append("\n\n".join(page_parts))

            result = "\n\n".join(parts)
            logger.info(f"PDF 완료: {fname} → {len(result)}자")
            return result
        except Exception as e:
            logger.warning(f"pdfplumber 실패 [{fname}], PyMuPDF로 재시도: {e}")
            return self._extract_pdf_fitz(file_path, fname)

    def _extract_pdf_fitz(self, file_path: str, fname: str) -> str:
        doc = None
        try:
            import fitz
            doc = fitz.open(file_path)
            parts = []
            for page in doc:
                text = page.get_text("text").strip()
                cid_count = len(re.findall(r'\(cid:\d+\)', text))
                has_cid = cid_count > 5 or (len(text) > 0 and cid_count / max(len(text), 1) > 0.05)
                if len(text) > 30 and not has_cid:
                    parts.append(text)
            result = "\n".join(parts)
            logger.info(f"PDF 완료: {fname} → {len(result)}자")
            return result
        except Exception as e:
            logger.warning(f"PDF 추출 실패 [{fname}]: {e}")
            return ""
        finally:
            if doc:
                doc.close()

    def _extract_xlsx(self, file_path: str) -> str:
        fname = os.path.basename(file_path)
        ext = os.path.splitext(file_path)[1].lower()
        logger.info(f"Excel 추출: {fname}")
        try:
            if ext == ".xls":
                return self._extract_xls_fallback(file_path, fname)
            import openpyxl
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            parts = []
            for sheet in wb.worksheets:
                sheet_parts = [f"[시트: {sheet.title}]"]
                for row in sheet.iter_rows(values_only=True):
                    if all(v is None for v in row):
                        continue
                    cells = [str(v).strip() if v is not None else "" for v in row]
                    if not any(cells):
                        continue
                    sheet_parts.append(" | ".join(cells))
                if len(sheet_parts) > 1:
                    parts.append("\n".join(sheet_parts))
            wb.close()
            result = "\n\n".join(parts)
            logger.info(f"Excel 완료: {fname} → {len(result)}자")
            return result
        except Exception as e:
            logger.warning(f"Excel 추출 실패 [{fname}]: {e}")
            return ""

    def _extract_xls_fallback(self, file_path: str, fname: str) -> str:
        try:
            import xlrd
            wb = xlrd.open_workbook(file_path)
            parts = []
            for sheet in wb.sheets():
                sheet_parts = [f"[시트: {sheet.name}]"]
                for rx in range(sheet.nrows):
                    row = sheet.row_values(rx)
                    if not any(str(v).strip() for v in row):
                        continue
                    cells = [str(v).strip() for v in row]
                    sheet_parts.append(" | ".join(cells))
                if len(sheet_parts) > 1:
                    parts.append("\n".join(sheet_parts))
            result = "\n\n".join(parts)
            logger.info(f"XLS 완료: {fname} → {len(result)}자")
            return result
        except ModuleNotFoundError:
            logger.warning(f"xlrd 미설치 — .xls 추출 스킵: {fname}")
            return ""
        except Exception as e:
            logger.warning(f"XLS 추출 실패 [{fname}]: {e}")
            return ""

    def extract_text(self, file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        if ext in _HWP_EXTS:
            return self._extract_hwp(file_path)
        if ext == _PDF_EXT:
            return self._extract_pdf(file_path)
        if ext in _XLSX_EXTS:
            return self._extract_xlsx(file_path)
        return ""

    def maybe_reset_ocr_engine(self):
        pass


def hwp_to_pdf(hwp_path: str, timeout: int = 60) -> str | None:
    """
    HWP/HWPX → HTML(hwp5html) → PDF(weasyprint) 변환.
    성공 시 임시 PDF 경로 반환 (호출자가 삭제 책임).
    실패 시 None.

    weasyprint는 별도 subprocess로 실행해 timeout 시 실제로 kill.
    """
    import sys
    fname = os.path.basename(hwp_path)
    try:
        hwp5html_bin = os.path.join(os.path.dirname(sys.executable), "hwp5html")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [hwp5html_bin, "--output", tmp, hwp_path],
                check=True, capture_output=True, timeout=cfg.HWP_TIMEOUT,
            )
            html_path = None
            for entry in ["index.xhtml", "index.html"]:
                p = os.path.join(tmp, entry)
                if os.path.exists(p):
                    html_path = p
                    break
            if not html_path:
                return None

            pdf_fd, pdf_path = tempfile.mkstemp(suffix=".pdf", prefix="hwp_")
            os.close(pdf_fd)

            # weasyprint를 별도 subprocess로 실행 — timeout 시 실제로 kill 가능
            weasyprint_script = (
                "import logging; "
                "[logging.getLogger(n).setLevel(logging.ERROR) "
                " for n in ('weasyprint','fontTools','fonttools',"
                "'fontTools.subset','fontTools.ttLib','fontTools.subset.timer')]; "
                "from weasyprint import HTML; "
                f"HTML(filename={html_path!r}, base_url={tmp!r}).write_pdf({pdf_path!r})"
            )
            try:
                subprocess.run(
                    [sys.executable, "-c", weasyprint_script],
                    timeout=timeout,
                    capture_output=True,
                )
            except subprocess.TimeoutExpired:
                logger.warning(f"HWP→PDF 타임아웃 [{fname}] — {timeout}초 초과, 스킵")
                try:
                    os.unlink(pdf_path)
                except Exception:
                    pass
                return None

            if not os.path.exists(pdf_path) or os.path.getsize(pdf_path) == 0:
                try:
                    os.unlink(pdf_path)
                except Exception:
                    pass
                return None

            logger.info(f"HWP→PDF 완료: {fname} → {pdf_path}")
            return pdf_path
    except Exception as e:
        logger.warning(f"HWP→PDF 실패 [{fname}]: {e}")
        return None
