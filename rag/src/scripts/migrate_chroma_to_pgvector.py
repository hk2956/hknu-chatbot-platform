from __future__ import annotations


def main() -> None:
    raise SystemExit(
        "ChromaDB migration requires the legacy Chroma collection path. "
        "Prefer rebuilding chunks from original notice/file text and re-embedding."
    )


if __name__ == "__main__":
    main()
