import json
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[2]
MAP_DATA_DIR = BASE_DIR / "data" / "map"


def read_json_list(filename: str) -> list[dict[str, Any]]:
    path = MAP_DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"지도 데이터 파일을 찾을 수 없습니다: {path}")

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(f"{filename} 파일은 JSON 배열이어야 합니다.")

    return data


def load_buildings() -> list[dict[str, Any]]:
    return read_json_list("buildings.json")


def load_waypoints() -> list[dict[str, Any]]:
    return read_json_list("waypoints.json")


def load_edges() -> list[dict[str, Any]]:
    return read_json_list("edges.json")