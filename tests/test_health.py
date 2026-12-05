from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


def test_liveness(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_readiness_with_database(client):
    res = client.get("/health/ready")
    assert res.status_code == 200
    assert res.json()["database"] == "up"


def test_readiness_without_database(client):
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    res = client.get("/health/ready")
    assert res.status_code == 503
    assert res.json()["database"] == "down"


def test_openapi_is_served(client):
    res = client.get("/openapi.json")
    assert res.status_code == 200
    assert "/api/v1/projects" in res.json()["paths"]
