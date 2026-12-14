"""Initial Phase 1 tests for AgriOptima AI backend scaffolding."""

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    """Health endpoint should return 200 and expected metadata."""
    response = client.get(f"{settings.api_prefix}/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == settings.app_name
    assert payload["version"] == settings.app_version
    assert payload["num_zones"] == 5
    assert payload["default_max_evaluations"] == 2000
    assert isinstance(payload["numpy_version"], str) and len(payload["numpy_version"]) > 0


def test_openapi_schema_loads() -> None:
    """FastAPI OpenAPI schema should be generated cleanly."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == settings.app_name
