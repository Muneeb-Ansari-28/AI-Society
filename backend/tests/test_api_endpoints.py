import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database.models import Base
from app.database.repository import Repository
from app.database.session import get_db
from app.simulation import scheduler as scheduler_module
from app.simulation.persistence import PersistenceManager


@pytest.fixture(scope="module")
def client():
    """Isolated TestClient backed by a temporary SQLite database (never mutates production DB)."""
    fd, db_path = tempfile.mkstemp(prefix="tiny_society_test_", suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path.replace(os.sep, '/')}"
    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    Base.metadata.create_all(bind=test_engine)
    seed_db = TestingSessionLocal()
    try:
        Repository.initialize_default_data(seed_db)
    finally:
        seed_db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    orig_scheduler_session_local = scheduler_module.SessionLocal
    app.dependency_overrides[get_db] = override_get_db
    scheduler_module.SessionLocal = TestingSessionLocal
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
        scheduler_module.SessionLocal = orig_scheduler_session_local
        test_engine.dispose()
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except OSError:
                pass


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert "ollama_model" in data

def test_get_all_agents(client):
    resp = client.get("/api/agents")
    assert resp.status_code == 200
    agents = resp.json()
    assert len(agents) == 5
    ids = [a["id"] for a in agents]
    assert set(ids) == {"alex", "mia", "noah", "emma", "leo"}

def test_get_agent_detail(client):
    resp = client.get("/api/agents/alex")
    assert resp.status_code == 200
    agent = resp.json()
    assert agent["id"] == "alex"
    assert agent["name"] == "Alex"
    assert "energy" in agent
    assert "inventory" in agent

def test_get_agent_memories(client):
    resp = client.get("/api/agents/alex/memories")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

def test_get_agent_promises(client):
    resp = client.get("/api/agents/alex/promises")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

def test_get_agent_relationships(client):
    resp = client.get("/api/agents/alex/relationships")
    assert resp.status_code == 200
    rels = resp.json()
    assert isinstance(rels, dict)
    assert "mia" in rels

def test_command_agent_move(client):
    resp = client.post("/api/agents/alex/move", json={"location": "town_square"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["location"] == "town_square"

def test_simulation_world_state(client):
    resp = client.get("/api/simulation/world")
    assert resp.status_code == 200
    world = resp.json()
    assert "day" in world
    assert "period" in world
    assert "timeString" in world

def test_simulation_controls(client):
    pause_res = client.post("/api/simulation/pause")
    assert pause_res.status_code == 200
    assert pause_res.json()["is_running"] is False
    assert client.get("/api/simulation/world").json()["is_running"] is False

    start_res = client.post("/api/simulation/start")
    assert start_res.status_code == 200
    assert start_res.json()["is_running"] is True
    assert client.get("/api/simulation/world").json()["is_running"] is True

    speed_res = client.post("/api/simulation/speed", json={"speed": 2.0})
    assert speed_res.status_code == 200
    assert speed_res.json()["speed"] == 2.0
    assert client.get("/api/simulation/world").json()["speed"] == 2.0

    # Clamping above max and rejecting non-positive speed
    clamped_res = client.post("/api/simulation/speed", json={"speed": 25.0})
    assert clamped_res.status_code == 200
    assert clamped_res.json()["speed"] == 10.0

    invalid_speed = client.post("/api/simulation/speed", json={"speed": 0})
    assert invalid_speed.status_code == 422

    # Restore default speed
    client.post("/api/simulation/speed", json={"speed": 1.0})

def test_nonexistent_agent_returns_404(client):
    assert client.get("/api/agents/unknown_npc/memories").status_code == 404
    assert client.get("/api/agents/unknown_npc/promises").status_code == 404
    assert client.post("/api/agents/unknown_npc/memories", json={"text": "hello"}).status_code == 404

def test_simulation_events(client):
    resp = client.get("/api/simulation/events")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

def test_simulation_save_load_info(client):
    save_name = "api_test_save"
    try:
        save_res = client.post("/api/simulation/save", json={"save_name": save_name})
        assert save_res.status_code == 200
        save_data = save_res.json()
        assert save_data["status"] == "success"
        assert "message" in save_data

        info_res = client.get(f"/api/simulation/save/info?name={save_name}")
        assert info_res.status_code == 200
        info = info_res.json()
        assert info["exists"] is True

        load_res = client.post("/api/simulation/load", json={"save_name": save_name})
        assert load_res.status_code == 200
        load_data = load_res.json()
        assert load_data["status"] == "success"
        assert "message" in load_data
    finally:
        path = PersistenceManager.get_save_path(save_name)
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass

@pytest.mark.asyncio
async def test_live_agent_chat_with_ollama(client):
    """Tests interactive user dialogue with live Llama 3.2."""
    resp = client.post("/api/agents/alex/interact", json={"message": "Good morning Alex, how are your crops?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["agent_id"] == "alex"
    assert len(data["response"]) > 0
    print("Alex replied:", data["response"])
