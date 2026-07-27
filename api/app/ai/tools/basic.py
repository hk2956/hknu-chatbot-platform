import re
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic_ai import RunContext


KST = ZoneInfo("Asia/Seoul")


async def calculate_expression(ctx: RunContext[None], expression: str) -> str:
    """수학 수식을 계산합니다. 사칙연산만 지원합니다."""
    if not re.match(r"^[\d\s\+\-\*\/\(\)\.]+$", expression):
        return "사칙연산(+, -, *, /)만 지원합니다."

    try:
        result = eval(expression, {"__builtins__": None}, {})
        return str(result)
    except ZeroDivisionError:
        return "0으로 나눌 수 없습니다."
    except Exception as e:
        return f"계산 중 오류 발생: {str(e)}"


async def calculate_date(
    ctx: RunContext[None],
    operation: Literal["days_between", "days_until", "days_after", "age"],
    date1: str | None = None,
    date2: str | None = None,
    days: int | None = None,
) -> str:
    """
    날짜 계산 전용 도구입니다. 날짜가 확정된 계산 질문에만 사용합니다.

    Args:
        operation: 수행할 계산 종류입니다. 반드시 다음 중 하나만 사용합니다.
            - days_between: date1과 date2 사이의 일수 계산
            - days_until: 오늘부터 date1까지 남은 일수 또는 지난 일수 계산
            - days_after: 오늘부터 days일 뒤 날짜 계산
            - age: date1 생년월일 기준 만 나이 계산
        date1: YYYY-MM-DD 형식의 날짜입니다. days_until, age, days_between에서 사용합니다.
        date2: YYYY-MM-DD 형식의 날짜입니다. days_between에서만 사용합니다.
        days: 정수 일수입니다. days_after에서만 사용합니다.

    올바른 호출 예:
        {"operation": "days_between", "date1": "2026-05-25", "date2": "2026-06-01"}

    잘못된 호출 예:
        {"date1": "{\"operation\":\"days_between\",\"date1\":\"2026-05-25\",\"date2\":\"2026-06-01\"}"}
    """
    today = datetime.now(KST).date()

    try:
        if operation == "days_between":
            if date1 is None or date2 is None:
                return "date1과 date2 값이 필요합니다."
            d1 = date.fromisoformat(date1)
            d2 = date.fromisoformat(date2)
            return f"{abs((d2 - d1).days)}일"

        if operation == "days_until":
            if date1 is None:
                return "date1 값이 필요합니다."
            target = date.fromisoformat(date1)
            diff = (target - today).days
            if diff == 0:
                return "오늘입니다!"
            if diff > 0:
                return f"{diff}일 남았습니다."
            return f"{abs(diff)}일 지났습니다."

        if operation == "days_after":
            if days is None:
                return "days 값이 필요합니다."
            return (today + timedelta(days=days)).strftime("%Y년 %m월 %d일")

        if operation == "age":
            if date1 is None:
                return "date1 값이 필요합니다."
            birth = date.fromisoformat(date1)
            age = today.year - birth.year - (
                (today.month, today.day) < (birth.month, birth.day)
            )
            return f"만 {age}세"

        return "알 수 없는 operation입니다."

    except Exception as e:
        return f"날짜 계산 중 오류: {str(e)}"
