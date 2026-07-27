# app/common/ui_events.py

from datetime import date

from app.common.event_bus import event_bus


def serialize_calendar_events(events: list[dict]) -> list[dict]:
    result = []

    for event in events:
        item = dict(event)

        for key in ("from_date", "to_date"):
            value = item.get(key)

            if hasattr(value, "isoformat"):
                item[key] = value.isoformat()

        result.append(item)

    return result


async def push_ui_event(
    session_id: str,
    event: str,
    data: dict | None = None,
) -> None:
    await event_bus.publish(session_id, event, data or {})


async def show_calendar_events(
    session_id: str,
    events: list[dict],
    year: int | None = None,
    month: int | None = None,
    from_date: date | str | None = None,
    to_date: date | str | None = None,
) -> None:
    data = {"events": serialize_calendar_events(events)}

    if year is not None:
        data["year"] = year

    if month is not None:
        data["month"] = month

    if from_date is not None:
        data["from_date"] = (
            from_date.isoformat() if hasattr(from_date, "isoformat") else from_date
        )

    if to_date is not None:
        data["to_date"] = (
            to_date.isoformat() if hasattr(to_date, "isoformat") else to_date
        )

    await push_ui_event(
        session_id,
        "calendar.events",
        data,
    )


async def show_calendar_year(
    session_id: str,
    year: int,
    events: list[dict],
) -> None:
    await push_ui_event(
        session_id,
        "calendar.year",
        {
            "year": year,
            "events": serialize_calendar_events(events),
        },
    )


async def show_notice(session_id: str, ids: list[str], uncertain: bool = False) -> None:
    await push_ui_event(
        session_id,
        "notice.show",
        {
            "ids": ids,
            "uncertain": uncertain,
        },
    )


async def show_route(session_id: str, from_id: int, to_id: int) -> None:
    await push_ui_event(
        session_id,
        "map.route",
        {
            "from_id": from_id,
            "to_id": to_id,
        },
    )


async def open_map(session_id: str, building_id: int | None = None) -> None:
    await push_ui_event(
        session_id,
        "map.open",
        {
            "building_id": building_id, # HIGHLIGHT
        },
    )


async def alert(session_id: str, message: str) -> None:
    await push_ui_event(
        session_id,
        "ui.alert",
        {
            "message": message,
        },
    )
