import psycopg
import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize(
    ("available", "status_code", "status"),
    [(True, 200, "ok"), (False, 503, "unavailable")],
)
def test_health(
    monkeypatch: pytest.MonkeyPatch, available: bool, status_code: int, status: str
) -> None:
    def check_database() -> None:
        if not available:
            raise psycopg.OperationalError("private connection details")

    monkeypatch.setattr(main, "check_database", check_database)

    response = TestClient(main.app).get("/health")

    assert response.status_code == status_code
    assert response.json() == {
        "status": status,
        "database": status,
        "live_enabled": False,
    }
