import os
import tempfile

import pytest

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-0123456789"
os.environ.pop("GEMINI_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_in_memory_rate_limits():
    """Aísla los límites en memoria entre casos; dentro de cada caso siguen activos."""
    limiter.hits.clear()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin(client):
    r = client.post("/api/auth/register", json={"email": "admin@t.io", "name": "Admin", "password": "Password123"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def analyst(client, admin):
    r = client.post("/api/auth/register", json={"email": "ana@t.io", "name": "Ana", "password": "Password123"})
    assert r.json()["user"]["role"] == "analista"
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def auditor(client, admin):
    r = client.post("/api/users", headers=admin, json={"email": "aud@t.io", "name": "Aud", "password": "Password123", "role": "auditor"})
    assert r.status_code == 200
    t = client.post("/api/auth/login", json={"email": "aud@t.io", "password": "Password123"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
