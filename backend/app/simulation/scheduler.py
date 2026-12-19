import asyncio
import logging
import random
from typing import Optional, List, Dict
from ..database.session import SessionLocal
from ..database.repository import Repository
from ..agents.decision_engine import DecisionEngine
from .action_executor import ActionExecutor
from ..social.relationship_manager import RelationshipManager
from ..social.conversation import ConversationEngine
from ..memory.memory_manager import memory_manager
from ..memory.promise_tracker import promise_tracker
from .persistence import persistence_manager
from ..api.websocket import manager
from ..config import SIMULATION_TICK_SECONDS
from ..llm.prompts import format_time_string

logger = logging.getLogger("tiny_society.scheduler")

class SimulationScheduler:
    def __init__(self):
        self.is_running = True
        self.speed = 1.0
        self.task: Optional[asyncio.Task] = None
        # Staggered round-robin queue across all 5 agents
        self.agent_queue: List[str] = ["alex", "mia", "noah", "emma", "leo"]
        self.current_agent_index = 0
        self.last_conversation_time: Dict[str, float] = {}
        self.tick_count = 0

    def sync_from_db(self):
        db = SessionLocal()
        try:
            world = Repository.get_world_state(db)
            self.is_running = bool(world.get("is_running", True))
            self.speed = max(0.5, min(10.0, float(world.get("speed", 1.0))))
        finally:
            db.close()

    def _persist_world_flags(self, is_running: Optional[bool] = None, speed: Optional[float] = None):
        db = SessionLocal()
        try:
            Repository.update_world_state(db, is_running=is_running, speed=speed)
        finally:
            db.close()

    def start(self):
        self.sync_from_db()
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self._run_loop())
            logger.info("Simulation scheduler loop started.")

    async def stop(self):
        self.is_running = False
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        self.task = None
        logger.info("Simulation scheduler loop stopped.")

    def pause(self):
        self.is_running = False
        self._persist_world_flags(is_running=False)
        logger.info("Simulation scheduler paused.")

    def resume(self):
        self.is_running = True
        self._persist_world_flags(is_running=True)
        logger.info("Simulation scheduler resumed.")

    def set_speed(self, speed: float) -> float:
        self.speed = max(0.5, min(10.0, float(speed)))
        self._persist_world_flags(speed=self.speed)
        logger.info(f"Simulation speed set to {self.speed}x.")
        return self.speed

    async def _run_loop(self):
        while True:
            try:
                # Fast, responsive agent turns
                delay = max(0.4, SIMULATION_TICK_SECONDS / self.speed)
                await asyncio.sleep(delay)

                if not self.is_running:
                    continue

                db = SessionLocal()
                try:
                    # 1. Advance simulation clock (2 minutes per tick)
                    Repository.update_world_time(db, delta_minutes=2)
                    world = Repository.get_world_state(db)

                    # Expire overdue promises when a new day starts
                    expired_promises = promise_tracker.expire_overdue_promises(db, current_day=world.get("day", 1))
                    if expired_promises:
                        time_str = format_time_string(world.get("time_minutes", 510))
                        for p in expired_promises:
                            RelationshipManager.apply_social_interaction(
                                db=db,
                                source_id=p["agent_id"],
                                target_id=p["target_agent_id"],
                                interaction_type="talk",
                                topic=f"missed promise deadline: {p['content'][:30]}",
                                custom_trust_delta=-3,
                                custom_friendship_delta=-2,
                            )
                            Repository.add_event(
                                db=db,
                                agent_id=p["agent_id"],
                                agent_name=p["agent_id"].capitalize(),
                                event_type="promise_expired",
                                description=f"Missed deadline for promise to {p['target_agent_id'].capitalize()}: \"{p['content']}\"",
                                location="village",
                                timestamp=time_str,
                            )

                    # Broadcast world tick
                    await manager.broadcast({
                        "type": "world_tick",
                        "data": world
                    })

                    # Auto-save snapshot periodically
                    self.tick_count += 1
                    if self.tick_count % 30 == 0:
                        persistence_manager.save_state(db, "autosave")

                    # 2. Select next agent from round-robin queue
                    agent_id = self.agent_queue[self.current_agent_index]
                    self.current_agent_index = (self.current_agent_index + 1) % len(self.agent_queue)

                    agent = Repository.get_agent(db, agent_id)
                    if not agent:
                        continue

                    # 3. Retrieve memories, promises, nearby agents, and relationship context
                    all_agents = Repository.get_all_agents(db)
                    nearby_agents = [
                        a for a in all_agents
                        if a["id"] != agent_id and a["location"] == agent["location"]
                    ]
                    nearby_names = [a["name"] for a in nearby_agents]
                    nearby_ids = [a["id"] for a in nearby_agents]

                    rel_text = RelationshipManager.get_relationship_prompt_text(db, agent_id, nearby_ids)
                    mem_context = await memory_manager.build_agent_context_async(
                        db=db,
                        agent_id=agent_id,
                        situation=f"At {agent['location']} with energy {agent['energy']}",
                        nearby_agents=nearby_names,
                        current_day=world.get("day", 1),
                    )

                    # 4. Generate AI decision using Ollama Llama 3.2
                    decision = await DecisionEngine.decide_next_action(
                        agent=agent,
                        world=world,
                        memories=[m["text"] for m in mem_context["recent_memories"]],
                        nearby_agents=nearby_names,
                        relationships_text=rel_text,
                        promises_text=mem_context["promises_text"],
                        semantic_memories_text=mem_context["memories_text"],
                    )

                    # 5. Execute action & update database
                    result = ActionExecutor.execute(db, agent_id, decision)

                    # 6. Broadcast live action to Phaser frontend
                    await manager.broadcast({
                        "type": "agent_action",
                        "data": result
                    })

                    # 7. Check if a dynamic agent conversation should be triggered
                    target_id = result.get("target")
                    partner = Repository.get_agent(db, target_id) if target_id else (nearby_agents[0] if nearby_agents else None)

                    should_convo = partner and (
                        result["action"] in ["talk", "help", "trade"]
                        or (nearby_agents and result["action"] == "idle" and random.random() < 0.25)
                    )

                    if should_convo and partner:
                        pair_key = "_".join(sorted([agent_id, partner["id"]]))
                        now = asyncio.get_running_loop().time()
                        last_time = self.last_conversation_time.get(pair_key, 0)

                        # 60-second cooldown per pair to keep conversations natural and prevent talking loops
                        if now - last_time > (60.0 / self.speed):
                            self.last_conversation_time[pair_key] = now
                            convo = await ConversationEngine.generate_conversation(
                                db=db,
                                agent_a=agent,
                                agent_b=partner,
                                location_name=result["location"],
                                initial_topic=decision.get("reason")
                            )
                            await manager.broadcast({
                                "type": "agent_conversation",
                                "data": convo
                            })

                    # 8. Broadcast event log
                    await manager.broadcast({
                        "type": "event_logged",
                        "data": {
                            "id": result.get("event_id") or f"{agent_id}_{world.get('day')}_{world.get('time_minutes')}_{self.tick_count}",
                            "agent_id": agent_id,
                            "agent_name": agent["name"],
                            "type": result["action"],
                            "description": result["description"],
                            "location": result["location"],
                            "time": result["time"]
                        }
                    })

                finally:
                    db.close()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in scheduler tick: {e}", exc_info=True)
                await asyncio.sleep(2)

# Global singleton
scheduler = SimulationScheduler()
