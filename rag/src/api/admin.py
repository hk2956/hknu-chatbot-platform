from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from src import crawler_orchestrator as orch
from src.database import fetch, fetchrow
from src.repositories import jobs as job_repo

router = APIRouter(prefix="/admin")


@router.post("/crawl")
async def crawl():
    return await orch.run_crawl()


@router.post("/extract/{file_type}")
async def extract(file_type: str, force: bool = False):
    return await orch.run_extract_type(file_type, force)


@router.post("/embed/{file_type}")
async def embed(file_type: str):
    return await orch.run_embed_type(file_type=file_type)


@router.post("/artifacts/{file_type}")
async def build_artifacts(file_type: str):
    return await orch.run_build_artifacts(file_type)


@router.post("/restore-artifacts")
async def restore_artifacts():
    return await orch.run_restore_artifacts()


@router.post("/embed-notices")
async def embed_notices():
    return await orch.run_embed_notices()


@router.post("/reembed-all")
async def reembed_all():
    return await orch.run_embed_type(file_type=None)


@router.get("/job")
async def job():
    return orch.get_job()


@router.get("/jobs")
async def jobs(limit: int = 20):
    rows = await job_repo.list_jobs(limit)
    return {"jobs": [dict(row) for row in rows]}


@router.get("/progress")
async def progress():
    return orch.get_progress()


@router.post("/stop")
async def stop():
    return await orch.request_stop()


@router.get("/stats")
async def stats():
    notice = await fetchrow("SELECT COUNT(*) AS count FROM notices")
    chunks = await fetchrow(
        """
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE embedding_status='pending') AS pending,
            COUNT(*) FILTER (WHERE embedding_status='done') AS done,
            COUNT(*) FILTER (WHERE embedding_status='failed') AS failed
        FROM notice_chunks
        """
    )
    attachments = await fetch(
        """
        SELECT
            COALESCE(file_ext, 'unknown') AS file_ext,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE download_status='done') AS downloaded,
            COUNT(*) FILTER (WHERE parse_status='parsed') AS parsed,
            COUNT(*) FILTER (WHERE parse_status='pending') AS pending,
            COUNT(*) FILTER (WHERE parse_status='failed') AS failed,
            COUNT(*) FILTER (WHERE parse_status='unsupported') AS unsupported
        FROM notice_attachments
        GROUP BY COALESCE(file_ext, 'unknown')
        ORDER BY total DESC, file_ext
        """
    )
    chunk_groups = await fetch(
        """
        SELECT
            COALESCE(a.file_ext, c.source_type, 'unknown') AS source,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE c.embedding_status='pending') AS pending,
            COUNT(*) FILTER (WHERE c.embedding_status='done') AS done,
            COUNT(*) FILTER (WHERE c.embedding_status='failed') AS failed
        FROM notice_chunks c
        LEFT JOIN notice_attachments a ON a.attachment_id = c.attachment_id
        GROUP BY COALESCE(a.file_ext, c.source_type, 'unknown')
        ORDER BY pending DESC, failed DESC, total DESC, source
        """
    )
    embedding_queue = await fetch(
        """
        SELECT c.article_id, c.title, c.filename, c.source_type, c.embedding_status,
               c.created_at, COALESCE(a.file_ext, c.source_type, 'html') AS source
        FROM notice_chunks c
        LEFT JOIN notice_attachments a ON a.attachment_id = c.attachment_id
        WHERE c.embedding_status IN ('pending', 'failed')
        ORDER BY
            CASE c.embedding_status WHEN 'failed' THEN 0 ELSE 1 END,
            c.created_at
        LIMIT 10
        """
    )
    recent = await fetch(
        """
        SELECT article_id, title, published_at, board_label
        FROM notices
        ORDER BY published_at DESC NULLS LAST, created_at DESC
        LIMIT 8
        """
    )
    return {
        "notices": int(notice["count"] if notice else 0),
        "chunks": dict(chunks) if chunks else {"total": 0, "pending": 0, "done": 0, "failed": 0},
        "attachments": [dict(row) for row in attachments],
        "chunk_groups": [dict(row) for row in chunk_groups],
        "embedding_queue": [dict(row) for row in embedding_queue],
        "recent_notices": [dict(row) for row in recent],
    }


@router.get("/ui", response_class=HTMLResponse)
async def ui():
    return HTMLResponse(_ADMIN_HTML)


_ADMIN_HTML = """
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HKNU RAG Admin</title>
  <style>
    :root {
      --bg: #f5f7f8;
      --panel: #ffffff;
      --line: #d9e0e4;
      --text: #182026;
      --muted: #5f6c73;
      --accent: #0b6f77;
      --accent-dark: #07555c;
      --danger: #b42318;
      --ok: #167a3f;
      --warn: #a45b00;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 14px;
      line-height: 1.45;
    }
    header {
      height: 56px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 24px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
      position: sticky;
      top: 0;
      z-index: 10;
    }
    h1 {
      font-size: 18px;
      margin: 0;
      font-weight: 700;
      letter-spacing: 0;
    }
    main {
      max-width: 1280px;
      margin: 0 auto;
      padding: 20px 24px 36px;
      display: grid;
      gap: 16px;
    }
    section {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
    }
    h2 {
      font-size: 15px;
      margin: 0 0 12px;
      letter-spacing: 0;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 16px;
    }
    .span-4 { grid-column: span 4; }
    .span-5 { grid-column: span 5; }
    .span-7 { grid-column: span 7; }
    .span-8 { grid-column: span 8; }
    .span-12 { grid-column: span 12; }
    .metrics {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
    }
    .metric {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 12px;
      min-height: 72px;
      background: #fbfcfd;
    }
    .metric .label { color: var(--muted); font-size: 12px; }
    .metric .value { font-size: 24px; font-weight: 700; margin-top: 4px; }
    .progress {
      height: 10px;
      border-radius: 999px;
      background: #e8eef1;
      overflow: hidden;
      margin-top: 10px;
    }
    .progress span {
      display: block;
      height: 100%;
      width: 0;
      background: var(--accent);
    }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    button, select, input {
      height: 36px;
      border-radius: 6px;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--text);
      padding: 0 10px;
      font: inherit;
    }
    button {
      cursor: pointer;
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
      font-weight: 650;
    }
    button:hover { background: var(--accent-dark); }
    button.secondary {
      color: var(--text);
      background: #fff;
      border-color: var(--line);
    }
    button.danger {
      background: var(--danger);
      border-color: var(--danger);
    }
    input[type="checkbox"] {
      height: auto;
      width: auto;
      padding: 0;
    }
    .check {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      color: var(--muted);
      height: 36px;
    }
    .status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: var(--muted);
      font-size: 13px;
    }
    .dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: var(--ok);
    }
    .dot.running { background: var(--warn); }
    .dot.error { background: var(--danger); }
    pre {
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      background: #f1f4f6;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 12px;
      max-height: 280px;
      overflow: auto;
      font-size: 12px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    th, td {
      border-bottom: 1px solid var(--line);
      padding: 8px 6px;
      text-align: left;
      vertical-align: top;
    }
    th { color: var(--muted); font-weight: 700; }
    .hits {
      display: grid;
      gap: 8px;
    }
    .notice-list {
      display: grid;
      gap: 8px;
      max-height: 520px;
      overflow: auto;
    }
    .hit {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px;
      background: #fbfcfd;
    }
    .hit-title {
      font-weight: 700;
      margin-bottom: 4px;
    }
    .hit-meta {
      color: var(--muted);
      font-size: 12px;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      min-height: 22px;
      border-radius: 999px;
      padding: 2px 8px;
      background: #eef5f6;
      color: var(--accent-dark);
      font-size: 12px;
      font-weight: 700;
    }
    .pill.warn { background: #fff5e6; color: var(--warn); }
    .pill.danger { background: #fff0ee; color: var(--danger); }
    .section-head {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      margin-bottom: 12px;
    }
    .muted { color: var(--muted); }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      border-bottom: 1px solid var(--line);
      margin-top: 12px;
      padding-bottom: 8px;
    }
    .tab {
      background: #fff;
      color: var(--text);
      border-color: var(--line);
      max-width: 220px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .tab.active {
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
    }
    .preview-frame {
      width: 100%;
      height: 720px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      margin-top: 12px;
    }
    .notice-preview {
      margin-top: 12px;
      max-height: 720px;
      overflow: auto;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 16px;
    }
    .notice-preview h3 {
      margin: 0 0 8px;
      font-size: 18px;
      letter-spacing: 0;
    }
    .notice-preview .body {
      white-space: pre-wrap;
      line-height: 1.6;
    }
    .notice-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 14px;
    }
    .notice-actions a {
      display: inline-flex;
      align-items: center;
      min-height: 36px;
      border-radius: 6px;
      padding: 0 12px;
      background: var(--accent);
      color: #fff;
      text-decoration: none;
      font-weight: 700;
    }
    .notice-actions a.secondary {
      background: #fff;
      color: var(--text);
      border: 1px solid var(--line);
    }
    @media (max-width: 900px) {
      header { padding: 0 16px; }
      main { padding: 16px; }
      .grid { grid-template-columns: 1fr; }
      .span-4, .span-5, .span-7, .span-8, .span-12 { grid-column: span 1; }
      .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <header>
    <h1>HKNU RAG Admin</h1>
    <div class="status"><span id="jobDot" class="dot"></span><span id="jobText">idle</span></div>
  </header>
  <main>
    <section>
      <h2>상태 요약</h2>
      <div class="metrics">
        <div class="metric"><div class="label">저장된 공지</div><div id="mNotices" class="value">0</div></div>
        <div class="metric"><div class="label">임베딩 대상 조각</div><div id="mChunks" class="value">0</div></div>
        <div class="metric"><div class="label">임베딩 완료</div><div id="mEmbedded" class="value">0</div></div>
        <div class="metric"><div class="label">남은 임베딩</div><div id="mPending" class="value">0</div></div>
      </div>
      <div class="progress"><span id="embedProgress"></span></div>
      <div id="embedSummary" class="muted" style="margin-top:8px"></div>
    </section>

    <div class="grid">
      <section class="span-5">
        <h2>작업 실행</h2>
        <div class="toolbar">
          <button title="공지 목록과 첨부파일을 수집합니다." onclick="postJob('/admin/crawl')">공지 수집</button>
          <button title="공지 본문(html) 중 pending 상태만 임베딩합니다." onclick="postJob('/admin/embed-notices')">공지 본문 임베딩</button>
          <button title="모든 타입의 pending과 failed 조각만 임베딩합니다. done은 다시 하지 않습니다." onclick="postJob('/admin/reembed-all')">남은 임베딩 전체 처리</button>
          <button class="secondary" title="data/artifacts에 남아 있는 변환본을 DB에 다시 등록합니다." onclick="postJob('/admin/restore-artifacts')">미리보기 DB 복구</button>
          <button class="danger" onclick="postJob('/admin/stop')">중지 요청</button>
        </div>
        <div class="toolbar" style="margin-top:10px">
          <select id="extractType">
            <option value="pdf">pdf</option>
            <option value="office">office</option>
            <option value="excel">excel</option>
            <option value="word">word</option>
            <option value="presentation">presentation</option>
            <option value="pptx">pptx</option>
            <option value="hwp">hwp</option>
            <option value="hwpx">hwpx</option>
            <option value="zip">zip</option>
            <option value="text">text</option>
            <option value="image">image</option>
          </select>
          <label class="check" title="이미 parsed인 파일도 다시 변환합니다."><input id="forceExtract" type="checkbox">재변환</label>
          <button onclick="extract()">문서 텍스트/미리보기 변환</button>
          <button class="secondary" title="선택 타입의 pending과 failed 조각만 임베딩합니다. done은 다시 하지 않습니다." onclick="embedType()">선택 타입 남은 임베딩</button>
          <button class="secondary" onclick="buildPreview()">미리보기만 재생성</button>
        </div>
      </section>

      <section class="span-7">
        <h2>현재 작업</h2>
        <div id="jobHuman" class="hit" style="margin-bottom:10px"></div>
        <pre id="jobJson">{}</pre>
      </section>

      <section class="span-12">
        <h2>최근 작업 이력</h2>
        <table>
          <thead>
            <tr><th>작업</th><th>상태</th><th>진행</th><th>메시지</th><th>시작</th><th>종료</th></tr>
          </thead>
          <tbody id="jobRows"></tbody>
        </table>
      </section>

      <section class="span-5">
        <h2>검색</h2>
        <div class="toolbar">
          <input id="query" style="flex:1;min-width:220px" placeholder="예: 국가장학금 신청 기간">
          <select id="topK">
            <option value="3">3</option>
            <option value="5" selected>5</option>
            <option value="10">10</option>
          </select>
          <button onclick="search()">검색</button>
        </div>
        <div id="hits" class="hits" style="margin-top:12px"></div>
      </section>

      <section class="span-7">
        <h2>검색 컨텍스트</h2>
        <pre id="contextText"></pre>
      </section>

      <section class="span-12">
        <div class="section-head">
          <h2 style="margin:0">임베딩 진행 상황</h2>
          <span class="muted">pending/failed만 처리 대상입니다. done은 버튼을 눌러도 다시 임베딩하지 않습니다.</span>
        </div>
        <table>
          <thead>
            <tr><th>Source</th><th>Total</th><th>Done</th><th>Pending</th><th>Failed</th></tr>
          </thead>
          <tbody id="chunkGroupRows"></tbody>
        </table>
        <h2 style="margin-top:16px">다음 처리 대상</h2>
        <div id="embeddingQueue" class="hits"></div>
      </section>

      <section class="span-12">
        <h2>공지 목록</h2>
        <div class="toolbar">
          <button class="secondary" onclick="moveNoticePage(-1)">이전</button>
          <button class="secondary" onclick="moveNoticePage(1)">다음</button>
          <button onclick="loadNoticeList()">새로고침</button>
          <span id="noticePageLabel" class="muted"></span>
        </div>
        <div id="noticeList" class="notice-list" style="margin-top:12px"></div>
      </section>

      <section class="span-12">
        <h2>선택한 공지의 첨부파일</h2>
        <div class="toolbar">
          <input id="articleId" style="flex:1;min-width:240px" placeholder="article_id 입력">
          <button onclick="loadBundle()">불러오기</button>
        </div>
        <table style="margin-top:12px">
          <thead>
            <tr><th>File</th><th>Ext</th><th>Status</th><th>Links</th></tr>
          </thead>
          <tbody id="noticeAttachmentRows"></tbody>
        </table>
      </section>

      <section class="span-12">
        <h2>공지/첨부 미리보기</h2>
        <div id="bundleMeta" class="muted">공지 목록에서 첨부 보기를 선택하세요.</div>
        <div id="previewTabs" class="tabs"></div>
        <div id="previewPane"></div>
      </section>

      <section class="span-8">
        <h2>첨부파일 변환 상태</h2>
        <table>
          <thead>
            <tr><th>Ext</th><th>Total</th><th>Downloaded</th><th>Parsed</th><th>Pending</th><th>Failed</th><th>Unsupported</th></tr>
          </thead>
          <tbody id="attachmentRows"></tbody>
        </table>
      </section>

      <section class="span-4">
        <h2>최근 공지</h2>
        <div id="recentNotices" class="hits"></div>
      </section>
    </div>
  </main>

  <script>
    const $ = (id) => document.getElementById(id);
    const noticeLimit = 20;
    let noticeOffset = 0;
    let currentBundle = null;

    function pretty(value) {
      return JSON.stringify(value, null, 2);
    }

    async function getJson(url) {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
      return response.json();
    }

    async function postJson(url) {
      const response = await fetch(url, { method: 'POST' });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `${response.status} ${response.statusText}`);
      return payload;
    }

    async function postJob(url) {
      try {
        const payload = await postJson(url);
        $('jobJson').textContent = pretty(payload);
        await refresh();
      } catch (error) {
        $('jobJson').textContent = String(error);
      }
    }

    function extract() {
      const type = $('extractType').value;
      const force = $('forceExtract').checked ? 'true' : 'false';
      postJob(`/admin/extract/${encodeURIComponent(type)}?force=${force}`);
    }

    function embedType() {
      const type = $('extractType').value;
      postJob(`/admin/embed/${encodeURIComponent(type)}`);
    }

    function buildPreview() {
      const type = $('extractType').value;
      postJob(`/admin/artifacts/${encodeURIComponent(type)}`);
    }

    async function refresh() {
      const [job, progress, stats, jobs] = await Promise.all([
        getJson('/admin/job'),
        getJson('/admin/progress'),
        getJson('/admin/stats'),
        getJson('/admin/jobs?limit=10')
      ]);
      renderJob(job, progress);
      renderStats(stats);
      renderJobRows(jobs.jobs || []);
    }

    function renderJob(job, progress) {
      const running = Boolean(job.running);
      $('jobDot').className = `dot ${running ? 'running' : ''}`;
      const total = Number(job.total || 0);
      const done = Number(job.done || 0);
      const percent = total > 0 ? Math.round((done / total) * 100) : 0;
      $('jobText').textContent = running ? `${jobLabel(job.name)} ${done}/${total || '?'}` : 'idle';
      $('jobHuman').innerHTML = `
        <div class="hit-title">${running ? jobLabel(job.name) : '실행 중인 작업 없음'}</div>
        <div class="hit-meta">${escapeHtml(job.message || '')}</div>
        <div class="progress"><span style="width:${running ? percent : 0}%"></span></div>
        <div class="muted" style="margin-top:8px">${running && total ? `${percent}% 완료` : ''}${job.error ? ` · 오류: ${escapeHtml(job.error)}` : ''}</div>
      `;
      $('jobJson').textContent = pretty({ job, progress });
    }

    function renderJobRows(rows) {
      $('jobRows').innerHTML = rows.map(row => {
        const total = Number(row.total || 0);
        const done = Number(row.done || 0);
        const progress = total > 0 ? `${done}/${total}` : done ? `${done}` : '';
        return `
          <tr>
            <td>${escapeHtml(jobLabel(row.job_type || ''))}${row.target_type ? ` <span class="muted">(${escapeHtml(row.target_type)})</span>` : ''}</td>
            <td>${statusText(row.status)}</td>
            <td>${escapeHtml(progress)}</td>
            <td>${escapeHtml(row.error_message || row.message || '')}</td>
            <td>${formatDateTime(row.started_at || row.created_at)}</td>
            <td>${formatDateTime(row.finished_at)}</td>
          </tr>
        `;
      }).join('') || '<tr><td colspan="6" class="muted">작업 이력이 없습니다.</td></tr>';
    }

    function renderStats(stats) {
      const chunks = stats.chunks || {};
      const total = Number(chunks.total || 0);
      const done = Number(chunks.done || 0);
      const pending = Number(chunks.pending || 0);
      const failed = Number(chunks.failed || 0);
      const completePercent = total > 0 ? Math.round((done / total) * 100) : 0;
      $('mNotices').textContent = stats.notices || 0;
      $('mChunks').textContent = total;
      $('mEmbedded').textContent = done;
      $('mPending').textContent = pending + failed;
      $('embedProgress').style.width = `${completePercent}%`;
      $('embedSummary').textContent = `완료 ${done} / 전체 ${total} · pending ${pending} · failed ${failed}`;

      $('chunkGroupRows').innerHTML = (stats.chunk_groups || []).map(row => `
        <tr>
          <td><span class="pill">${escapeHtml(row.source)}</span></td>
          <td>${row.total}</td>
          <td>${row.done}</td>
          <td>${statusPill(row.pending, 'warn')}</td>
          <td>${statusPill(row.failed, 'danger')}</td>
        </tr>
      `).join('');

      $('embeddingQueue').innerHTML = (stats.embedding_queue || []).map(row => `
        <div class="hit">
          <div class="hit-title">${escapeHtml(row.title || row.filename || row.article_id || '')}</div>
          <div class="hit-meta">
            <span class="pill ${row.embedding_status === 'failed' ? 'danger' : 'warn'}">${escapeHtml(row.embedding_status)}</span>
            ${escapeHtml(row.source || row.source_type || '')}
            ${row.filename ? ` · ${escapeHtml(row.filename)}` : ''}
            · ${escapeHtml(row.article_id || '')}
          </div>
          <div style="margin-top:8px">
            <button class="secondary" onclick="setArticle('${escapeAttr(row.article_id || '')}')">공지 보기</button>
          </div>
        </div>
      `).join('') || '<div class="muted">남은 임베딩 대상이 없습니다.</div>';

      $('attachmentRows').innerHTML = (stats.attachments || []).map(row => `
        <tr>
          <td>${escapeHtml(row.file_ext)}</td>
          <td>${row.total}</td>
          <td>${row.downloaded}</td>
          <td>${row.parsed}</td>
          <td>${row.pending}</td>
          <td>${row.failed}</td>
          <td>${row.unsupported}</td>
        </tr>
      `).join('');

      $('recentNotices').innerHTML = (stats.recent_notices || []).map(row => `
        <div class="hit">
          <div class="hit-title">${escapeHtml(row.title || '')}</div>
          <div class="hit-meta">${escapeHtml(row.article_id || '')} · ${escapeHtml(row.board_label || '')} · ${formatDate(row.published_at)}</div>
          <div style="margin-top:8px">
            <button class="secondary" onclick="setArticle('${escapeAttr(row.article_id || '')}')">보기</button>
          </div>
        </div>
      `).join('');
    }

    async function search() {
      const response = await fetch('/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: $('query').value, k: Number($('topK').value) })
      });
      const payload = await response.json();
      $('contextText').textContent = payload.context || '';
      $('hits').innerHTML = (payload.hits || []).map(hit => `
        <div class="hit">
          <div class="hit-title">${escapeHtml(hit.title || '')}</div>
          <div class="hit-meta">
            ${escapeHtml(hit.article_id || '')} · score ${hit.score ?? ''} · ${escapeHtml(hit.source || '')}
            ${hit.matched_file ? ` · ${escapeHtml(hit.matched_file)}` : ''}
            ${hit.page_number ? ` · page ${hit.page_number}` : ''}
          </div>
          <div style="margin-top:8px">
            <button class="secondary" onclick="setArticle('${escapeAttr(hit.article_id || '')}')">공지/첨부 보기</button>
          </div>
        </div>
      `).join('') || '<div class="muted">검색 결과가 없습니다.</div>';
    }

    async function loadNoticeList() {
      const payload = await getJson(`/notices?limit=${noticeLimit}&offset=${noticeOffset}`);
      $('noticePageLabel').textContent = `${noticeOffset + 1} - ${noticeOffset + (payload.notices || []).length}`;
      $('noticeList').innerHTML = (payload.notices || []).map(row => `
        <div class="hit">
          <div class="hit-title">${escapeHtml(row.title || '')}</div>
          <div class="hit-meta">
            ${formatDate(row.published_at)} · ${escapeHtml(row.board_label || '')} · ${escapeHtml(row.article_id || '')}
          </div>
          <div style="margin-top:8px">
            <button class="secondary" onclick="setArticle('${escapeAttr(row.article_id || '')}')">첨부 보기</button>
            ${row.article_url ? `<a style="margin-left:8px" href="${escapeAttr(row.article_url)}" target="_blank">원문</a>` : ''}
          </div>
        </div>
      `).join('') || '<div class="muted">공지 목록이 없습니다.</div>';
    }

    function moveNoticePage(direction) {
      noticeOffset = Math.max(0, noticeOffset + direction * noticeLimit);
      loadNoticeList();
    }

    function setArticle(articleId) {
      $('articleId').value = articleId;
      loadBundle();
    }

    async function loadAttachments() {
      await loadBundle();
    }

    async function loadBundle() {
      const articleId = $('articleId').value.trim();
      if (!articleId) return;
      const payload = await getJson(`/notices/${encodeURIComponent(articleId)}/bundle`);
      currentBundle = payload;
      const notice = payload.notice || {};
      $('bundleMeta').textContent = `${escapeText(notice.title || '')} · ${escapeText(notice.board_label || '')} · ${formatDate(notice.published_at)}`;
      renderTabs(payload.tabs || []);
      if ((payload.tabs || []).length) {
        selectTab(payload.tabs[0].id);
      }
      $('noticeAttachmentRows').innerHTML = (payload.attachments || []).map(att => {
        const links = [
          att.view_url ? `<a href="${att.view_url}" target="_blank">미리보기</a>` : '',
          att.artifact_url ? `<a href="${att.artifact_url}" target="_blank">변환본</a>` : '',
          att.file_url ? `<a href="${att.file_url}" target="_blank">원본</a>` : ''
        ].filter(Boolean).join(' · ');
        return `
          <tr>
            <td>${escapeHtml(att.filename || '')}</td>
            <td>${escapeHtml(att.file_ext || '')}</td>
            <td>${escapeHtml(att.download_status || '')} / ${escapeHtml(att.parse_status || '')}</td>
            <td>${links}</td>
          </tr>
        `;
      }).join('');
    }

    function renderTabs(tabs) {
      $('previewTabs').innerHTML = tabs.map(tab => `
        <button class="tab" id="tab-${escapeAttr(tab.id)}" title="${escapeAttr(tab.title || tab.label || '')}" onclick="selectTab('${escapeAttr(tab.id)}')">
          ${escapeHtml(tab.label || '')}
        </button>
      `).join('');
    }

    function selectTab(tabId) {
      const tabs = (currentBundle && currentBundle.tabs) || [];
      const tab = tabs.find(item => item.id === tabId);
      if (!tab) return;
      for (const item of tabs) {
        const el = $(`tab-${item.id}`);
        if (el) el.className = `tab ${item.id === tab.id ? 'active' : ''}`;
      }
      if (tab.type === 'notice') {
        renderNoticeTab(tab);
      } else {
        renderAttachmentTab(tab);
      }
    }

    function renderNoticeTab(tab) {
      const notice = (currentBundle && currentBundle.notice) || {};
      const articleUrl = tab.article_url || tab.primary_url || notice.article_url || '';
      const extracted = tab.content_text || notice.content || '';
      $('previewPane').innerHTML = `
        <div class="notice-preview">
          <h3>${escapeHtml(notice.title || tab.title || '')}</h3>
          <div class="hit-meta">${escapeHtml(notice.article_id || '')} · ${escapeHtml(notice.board_label || '')} · ${formatDate(notice.published_at)}</div>
          <div class="notice-actions">
            ${articleUrl ? `<a href="${escapeAttr(articleUrl)}" target="_blank" rel="noopener">원문 페이지 열기</a>` : ''}
          </div>
          <h2 style="margin-top:18px">추출 텍스트</h2>
          <div class="muted">원문 레이아웃은 학교 공지 페이지를 기준으로 확인하고, 이 텍스트는 검색/RAG 확인용으로만 사용합니다.</div>
          <div class="body" style="margin-top:14px">${escapeHtml(extracted)}</div>
        </div>
      `;
    }

    function renderAttachmentTab(tab) {
      const url = tab.view_url || tab.artifact_url || tab.file_url;
      if (!url) {
        $('previewPane').innerHTML = '<div class="notice-preview muted">미리보기 URL이 없습니다.</div>';
        return;
      }
      $('previewPane').innerHTML = `
        <iframe class="preview-frame" src="${url}" title="${escapeAttr(tab.title || '')}"></iframe>
      `;
    }

    function formatDate(value) {
      if (!value) return '';
      return String(value).slice(0, 10);
    }

    function formatDateTime(value) {
      if (!value) return '';
      return String(value).replace('T', ' ').slice(0, 19);
    }

    function statusText(status) {
      const type = status === 'failed' ? 'danger' : status === 'running' ? 'warn' : '';
      return `<span class="pill ${type}">${escapeHtml(status || '')}</span>`;
    }

    function statusPill(value, type) {
      const count = Number(value || 0);
      return `<span class="pill ${count ? type : ''}">${count}</span>`;
    }

    function jobLabel(name) {
      const labels = {
        crawl: '공지 수집',
        embed_notices: '공지 본문 임베딩',
        embed_all: '남은 임베딩 전체 처리',
        extract_pdf: 'PDF 변환',
        extract_office: '오피스 변환',
        extract_excel: 'Excel 변환',
        extract_word: 'Word 변환',
        extract_presentation: 'PPT 변환',
        extract_hwp: 'HWP 변환',
        extract_zip: 'ZIP 변환',
        artifacts_pdf: 'PDF 미리보기 재생성',
        artifacts_office: '오피스 미리보기 재생성',
        artifacts_excel: 'Excel 미리보기 재생성',
        artifacts_word: 'Word 미리보기 재생성',
        artifacts_presentation: 'PPT 미리보기 재생성',
        artifacts_hwp: 'HWP 미리보기 재생성',
        artifacts_zip: 'ZIP 미리보기 재생성',
        restore_artifacts: '미리보기 DB 복구'
      };
      return labels[name] || name || '작업';
    }

    function escapeHtml(value) {
      return String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
    }

    function escapeText(value) {
      return String(value ?? '');
    }

    function escapeAttr(value) {
      return escapeHtml(value).replaceAll('`', '&#096;');
    }

    refresh();
    loadNoticeList();
    $('query').addEventListener('keydown', (event) => {
      if (event.key === 'Enter') search();
    });
    setInterval(refresh, 3000);
  </script>
</body>
</html>
"""
