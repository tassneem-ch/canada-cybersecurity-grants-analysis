"""Shared configuration helpers."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"


def load_json(name: str) -> dict:
    path = CONFIG_DIR / name if not Path(name).is_absolute() else Path(name)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def settings() -> dict:
    return load_json("settings.json")


@lru_cache(maxsize=1)
def sources() -> dict:
    return load_json("sources.json")


@lru_cache(maxsize=1)
def institutions() -> list[dict]:
    return load_json("institutions.json")["institutions"]


def paths() -> dict[str, Path]:
    out = {}
    for key, rel in settings()["paths"].items():
        p = PROJECT_ROOT / rel
        p.mkdir(parents=True, exist_ok=True)
        out[key] = p
    return out


def database_url() -> str:
    """SQLite by default; set DATABASE_URL=postgresql+psycopg://... for PostgreSQL."""
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    db_dir = PROJECT_ROOT / settings()["paths"]["db"]
    db_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(db_dir / 'ccrf.sqlite').as_posix()}"


def all_sources() -> list[dict]:
    """Flatten the source registry into a list of source dicts."""
    out: list[dict] = []
    for group_code, group in sources().items():
        if group_code == "ACADEMIC":
            for s in group["sources"]:
                s = dict(s)
                s["group_code"] = "ACADEMIC"
                s["group_label"] = group["label"]
                out.append(s)
            continue
        for s in group["sources"]:
            s = dict(s)
            s["group_code"] = group_code
            s["group_label"] = group["label"]
            out.append(s)
    return out


def get_source(source_id: str) -> dict | None:
    for s in all_sources():
        if s["id"] == source_id:
            return s
    return None
