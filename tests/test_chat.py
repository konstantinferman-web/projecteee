import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import Base
from app.routers import auth_routes, chat_routes

TEST_DB_URL = "sqlite:///./test_gym.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[auth_routes.get_db] = override_get_db
app.dependency_overrides[chat_routes.get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

def test_register_and_login():
    r = client.post("/auth/register", json={"username": "testuser", "password": "secret123"})
    assert r.status_code == 200
    r = client.post("/auth/login", json={"username": "testuser", "password": "secret123"})
    assert r.status_code == 200
    assert r.json()["access_token"]

def test_session_and_message():
    client.post("/auth/register", json={"username": "user2", "password": "secret123"})
    token = client.post("/auth/login", json={"username": "user2", "password": "secret123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    r = client.post("/chat/session", headers=headers)
    assert r.status_code == 200
    session_id = r.json()["id"]

    r = client.post("/chat/message", headers=headers, json={"session_id": session_id, "text": "привет"})
    assert r.status_code == 200

    r = client.get(f"/chat/history/{session_id}", headers=headers)
    assert r.status_code == 200
    history = r.json()
    assert len(history) == 2
    assert history[0]["sender"] == "user"
    assert history[1]["sender"] == "bot"