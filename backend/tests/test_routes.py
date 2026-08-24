import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.config import settings
import app.routes.meetings as meetings_module


@pytest.fixture()
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(bind=engine)
    TestSessionLocal = sessionmaker(bind=engine)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(meetings_module, "run_pipeline", lambda meeting_id: None)
    monkeypatch.setattr(settings, "audio_storage_dir", str(tmp_path / "audio"))

    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_upload_rejects_unsupported_extension(client):
    response = client.post("/meetings", files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")})
    assert response.status_code == 415


def test_upload_rejects_oversized_file(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_size_mb", 0)
    response = client.post("/meetings", files={"file": ("audio.mp3", io.BytesIO(b"fake-bytes"), "audio/mpeg")})
    assert response.status_code == 413


def test_upload_accepts_valid_file_and_creates_meeting(client):
    response = client.post("/meetings", files={"file": ("audio.mp3", io.BytesIO(b"fake-bytes"), "audio/mpeg")})
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "uploaded"

    detail = client.get(f"/meetings/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["filename"] == "audio.mp3"


def test_list_meetings_returns_uploaded_meeting(client):
    client.post("/meetings", files={"file": ("audio.mp3", io.BytesIO(b"fake-bytes"), "audio/mpeg")})
    response = client.get("/meetings")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_missing_meeting_returns_404(client):
    response = client.get("/meetings/does-not-exist")
    assert response.status_code == 404


def test_delete_meeting_removes_it(client):
    upload = client.post("/meetings", files={"file": ("audio.mp3", io.BytesIO(b"fake-bytes"), "audio/mpeg")})
    meeting_id = upload.json()["id"]
    response = client.delete(f"/meetings/{meeting_id}")
    assert response.status_code == 204
    assert client.get(f"/meetings/{meeting_id}").status_code == 404
