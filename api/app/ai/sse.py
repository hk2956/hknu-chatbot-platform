def sse_data(text: str) -> str:
    """
    기존 프론트 호환 SSE 형식:
        data: ...

    빈 줄로 이벤트 종료.
    """
    escaped = text.replace("\n", "\\n")
    return f"data: {escaped}\n\n"


def text_event(content: str) -> str:
    return sse_data(content)


def think_event(content: str) -> str:
    return sse_data(f"[THINK]{content}[/THINK]")


def tool_event(name: str, query: str | None = None) -> str:
    return sse_data(f"[TOOL]{name}|{query or 'N/A'}[/TOOL]")


def error_event(message: str) -> str:
    return sse_data(f"[ALERT]{message}[/ALERT]")


def done_event() -> str:
    """
    기존 프론트가 [DONE]을 처리하지 못하면 stream.py에서 호출하지 않아도 된다.
    """
    return sse_data("[DONE]")
