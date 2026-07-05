import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.routing import route_for_category, all_routes


def test_known_category_routes_correctly():
    route = route_for_category("garbage")
    assert route["department"] == "Solid Waste Management Department"
    assert route["sla_hours"] == 48


def test_unknown_category_falls_back_to_other():
    route = route_for_category("nonexistent_category")
    assert route["department"] == "General Grievance Cell"


def test_all_routes_have_required_fields():
    for route in all_routes():
        assert "category" in route
        assert "department" in route
        assert "contact_email" in route
        assert "sla_hours" in route
        assert isinstance(route["sla_hours"], int)
