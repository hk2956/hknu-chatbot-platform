from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Board:
    board_id: str
    label: str
    url: str


BOARDS: tuple[Board, ...] = (
    Board("kor-69", "한경공지", "https://www.hknu.ac.kr/kor/561/subview.do"),
    Board("kor-academic", "학사공지", "https://www.hknu.ac.kr/kor/562/subview.do"),
    Board("kor-scholarship", "장학공지", "https://www.hknu.ac.kr/kor/563/subview.do"),
    Board("kor-graduate", "대학원공지", "https://www.hknu.ac.kr/kor/564/subview.do"),
    Board("kor-career", "취창업공지", "https://www.hknu.ac.kr/kor/565/subview.do"),
    Board("kor-disabled", "장애학생지원공지", "https://www.hknu.ac.kr/kor/566/subview.do"),
)
