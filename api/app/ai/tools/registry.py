from pydantic_ai import CombinedToolset, FunctionToolset

from app.ai.tools.academic_calendar import (
    highlight_academic_calendar,
    search_academic_calendar,
)
from app.ai.tools.basic import (
    calculate_date,
    calculate_expression,
)
from app.ai.tools.map import (
    display_route,
    highlight_building,
    open_campus_map,
    search_campus_building,
)
from app.ai.tools.notice import search_hknu_notice
from app.ai.tools.tour import (
    continue_campus_tour,
    start_campus_tour,
    stop_campus_tour,
)

default_toolset = FunctionToolset(
    tools=[
        calculate_expression,
        calculate_date,
    ]
)

calendar_toolset = FunctionToolset(
    tools=[
        search_academic_calendar,
        highlight_academic_calendar,
    ]
)

map_toolset = FunctionToolset(
    tools=[
        open_campus_map,
        search_campus_building,
        highlight_building,
        display_route,
    ]
)

notice_toolset = FunctionToolset(
    tools=[
        search_hknu_notice,
    ]
)

tour_start_toolset = FunctionToolset(
    tools=[
        start_campus_tour,
    ]
)

tour_control_toolset = FunctionToolset(
    tools=[
        continue_campus_tour,
        stop_campus_tour,
    ]
)

tour_toolset = default_toolset

chat_toolset = CombinedToolset([
    default_toolset,
    calendar_toolset,
    map_toolset,
    notice_toolset,
    tour_start_toolset,
])

# Backward-compatible name for older imports.
basic_toolset = chat_toolset
