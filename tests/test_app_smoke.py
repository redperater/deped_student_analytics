from app.main import create_app


def test_app_can_be_created():
    app = create_app()
    included_prefixes = [getattr(getattr(route, "original_router", None), "prefix", None) for route in app.routes]

    assert app.title == "DepEd Student Analytics"
    assert any(getattr(route, "path", None) == "/" for route in app.routes)
    assert "/attendance" in included_prefixes
    assert "/reports" in included_prefixes
