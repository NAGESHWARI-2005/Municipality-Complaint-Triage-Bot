"""
Routing suggestion engine — maps a classified category to a department,
contact email, and SLA using data/routing_table.json.
"""
import json
from functools import lru_cache
from typing import Dict

from backend.config import settings


@lru_cache()
def _load_routes() -> Dict[str, dict]:
    with open(settings.routing_table_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return {r["category"]: r for r in raw["routes"]}


def route_for_category(category: str) -> dict:
    """Returns the routing entry for a category, falling back to 'other'."""
    routes = _load_routes()
    return routes.get(category, routes["other"])


def all_routes() -> list[dict]:
    return list(_load_routes().values())
