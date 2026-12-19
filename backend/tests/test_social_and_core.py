import json
import pytest
from unittest.mock import AsyncMock, patch

from app.api.websocket import ConnectionManager
from app.database.models import WorldStateModel, MemoryModel, EventModel
from app.database.repository import Repository
from app.memory.memory_manager import MemoryManager
from app.memory.promise_tracker import PromiseTracker
from app.simulation.persistence import PersistenceManager
from app.social.conversation import ConversationEngine
from app.social.relationship_manager import RelationshipManager


@pytest.mark.asyncio
async def test_conversation_engine_clamps_llm_deltas_and_fallback(db_session):
    """LLM trust/friendship deltas are clamped to [-10, 10] and all 10 agent pairs have tailored fallbacks."""
    emma = Repository.get_agent(db_session, "emma")
    noah = Repository.get_agent(db_session, "noah")
    leo = Repository.get_agent(db_session, "leo")
    mia = Repository.get_agent(db_session, "mia")

    # Verify tailored fallback dialogue exists for previously missing pairs
    line_en_a, line_en_b = ConversationEngine._get_fallback_dialogue("emma", "noah")
    assert "Noah" in line_en_a and "Emma" in line_en_b
    line_lm_a, line_lm_b = ConversationEngine._get_fallback_dialogue("leo", "mia")
    assert "Mia" in line_lm_a and "Leo" in line_lm_b

    extreme_payload = json.dumps({
        "topic": "herbal trade",
        "dialogue": [
            {"speaker": "emma", "text": "Thanks for saving the chamomile, Noah."},
            {"speaker": "noah", "text": "Always glad to keep the clinic stocked, Emma."},
        ],
        "outcome": "Warm trade discussion.",
        "trust_delta": 99,
        "friendship_delta": -50,
    })

    with patch("app.social.conversation.ollama_client.generate", new=AsyncMock(return_value=extreme_payload)), \
         patch("app.memory.embedding_service.embedding_service.get_embedding_sync", return_value=None):
        res = await ConversationEngine.generate_conversation(
            db=db_session,
            agent_a=emma,
            agent_b=noah,
            location_name="noah_shop",
        )

    assert res["trust_delta"] == 10
    assert res["friendship_delta"] == -10
    assert leo is not None and mia is not None


def test_relationship_manager_preserves_zero_delta(db_session):
    """Explicit custom_trust_delta=0 and custom_friendship_delta=0 are preserved rather than replaced by defaults."""
    before = Repository.get_relationship(db_session, "alex", "mia")
    assert before is not None

    after = RelationshipManager.apply_social_interaction(
        db=db_session,
        source_id="alex",
        target_id="mia",
        interaction_type="talk",
        topic="neutral weather chat",
        custom_trust_delta=0,
        custom_friendship_delta=0,
    )
    assert after["trust"] == before["trust"]
    assert after["friendship"] == before["friendship"]


def test_memory_manager_recency_decay_ranks_newer_higher(db_session):
    """Given equal similarity and importance, newer-day memories rank above older ones."""
    fake_hits = [
        {"memory_id": 1, "text": "Old harvest", "importance": 0.6, "similarity": 0.8, "day": 1},
        {"memory_id": 2, "text": "Recent harvest", "importance": 0.6, "similarity": 0.8, "day": 5},
    ]
    with patch("app.memory.memory_manager.embedding_service.get_embedding_sync", return_value=[0.1, 0.2]), \
         patch("app.memory.memory_manager.chroma_service.query_memories", return_value=fake_hits):
        results = MemoryManager.search_relevant_memories(
            db=db_session,
            agent_id="alex",
            query="harvest",
            n_results=2,
            current_day=5,
        )

    assert len(results) == 2
    assert results[0]["text"] == "Recent harvest"
    assert results[0]["combined_score"] > results[1]["combined_score"]


@pytest.mark.asyncio
async def test_websocket_manager_prunes_dead_connections():
    """broadcast() removes failed sockets while delivering to healthy sockets."""
    mgr = ConnectionManager()
    received = []

    class HealthySocket:
        async def accept(self):
            pass

        async def send_text(self, text: str):
            received.append(text)

    class DeadSocket:
        async def accept(self):
            pass

        async def send_text(self, text: str):
            raise RuntimeError("socket closed")

    healthy = HealthySocket()
    dead = DeadSocket()
    await mgr.connect(healthy)  # type: ignore[arg-type]
    await mgr.connect(dead)  # type: ignore[arg-type]

    await mgr.broadcast({"type": "ping"})
    assert len(received) == 1
    assert mgr.active_connections == [healthy]


def test_repository_update_world_time_day_rollover_preserves_remainder(db_session):
    """Rolling past midnight increments day and preserves remainder minutes."""
    world = db_session.query(WorldStateModel).filter_by(id=1).first()
    world.day = 1
    world.time_minutes = 1435  # 23:55
    world.speed = 1.0
    world.is_running = True
    db_session.commit()

    Repository.update_world_time(db_session, delta_minutes=10)
    updated = Repository.get_world_state(db_session)
    assert updated["day"] == 2
    assert updated["time_minutes"] == 5


def test_promise_location_matching_supports_readable_names(db_session):
    """Promise fulfillment matches readable location text ('town square') against snake_case ID ('town_square')."""
    Repository.create_promise(
        db=db_session,
        agent_id="alex",
        target_agent_id="mia",
        content="Let's meet at the town square tomorrow.",
        day_made=1,
        deadline_day=2,
    )
    fulfilled = PromiseTracker.check_and_fulfill(
        db=db_session,
        agent_id="alex",
        action="talk",
        action_detail="Chatting",
        location="town_square",
        target_agent=None,
    )
    assert len(fulfilled) == 1
    assert fulfilled[0]["status"] == "fulfilled"


def test_reset_world_clears_memories_and_events(db_session):
    """reset_world clears prior memories and events in addition to promises and relationships."""
    Repository.add_memory(db_session, "alex", "Old memory from previous run")
    Repository.add_event(db_session, "alex", "Alex", "work", "Old event", "wheat_field", "09:00 AM")
    assert db_session.query(MemoryModel).count() >= 1
    assert db_session.query(EventModel).count() >= 1

    with patch("app.simulation.persistence.chroma_service.clear_all") as mock_clear:
        PersistenceManager.reset_world(db_session)
        mock_clear.assert_called_once()

    assert db_session.query(MemoryModel).count() == 0
    # Only the fresh "reset" system event should exist
    events = db_session.query(EventModel).all()
    assert len(events) == 1
    assert events[0].event_type == "reset"
