import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..database.repository import Repository

PROMISE_PATTERNS = [
    r"(?:i will|i'll|i'm going to|i am going to|i'm bringing|i promise to|i plan to|i can bring|count on me to)\s+(?:bring|deliver|trade|give|meet|make|craft|help|have|bake|prepare|get)\s+([^.!?]+)",
    r"(?:let's meet|meet me at|see you at)\s+([^.!?]+)",
    r"(?:bring me|give me)\s+([^.!?]+)\s+(?:and i will|and i'll)\s+([^.!?]+)",
    r"(?:agreed to|deal:|we have a deal|it's a deal)\s*([^.!?]*)",
]

class PromiseTracker:
    """
    Detects, records, and tracks fulfillment of agent promises and commitments.
    Promises carry deadlines and actively influence agent decision making.
    """

    @staticmethod
    def extract_promise_text(text: str) -> Optional[str]:
        lowered = text.lower()
        # Look for explicit commitment phrases
        for pat in PROMISE_PATTERNS:
            match = re.search(pat, lowered)
            if match:
                return text.strip()

        # Catch keywords
        if any(w in lowered for w in [
            "i promise", "i swear", "i'll bring", "i will bring", "i'm bringing",
            "i'll have", "i will have", "i'll bake", "i will bake", "i'll craft",
            "i'll meet", "i will meet", "count on me", "it's a deal", "we have a deal"
        ]):
            return text.strip()

        return None

    @staticmethod
    def record_promise_if_detected(
        db: Session,
        speaker_id: str,
        listener_id: str,
        dialogue_text: str,
        current_day: int = 1,
    ) -> Optional[Dict[str, Any]]:
        promise_text = PromiseTracker.extract_promise_text(dialogue_text)
        if not promise_text:
            return None

        # Deadline is typically next day unless specified
        deadline_day = current_day + 1
        if "today" in dialogue_text.lower() or "tonight" in dialogue_text.lower():
            deadline_day = current_day
        elif "two days" in dialogue_text.lower() or "in a couple days" in dialogue_text.lower():
            deadline_day = current_day + 2

        created = Repository.create_promise(
            db=db,
            agent_id=speaker_id,
            target_agent_id=listener_id,
            content=promise_text,
            day_made=current_day,
            deadline_day=deadline_day,
            status="active",
        )

        return {
            "id": created.id,
            "agent_id": created.agent_id,
            "target_agent_id": created.target_agent_id,
            "content": created.content,
            "day_made": created.day_made,
            "deadline_day": created.deadline_day,
            "status": created.status,
        }

    @staticmethod
    def check_and_fulfill(
        db: Session,
        agent_id: str,
        action: str,
        action_detail: str,
        location: str,
        target_agent: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Checks if an agent's current action fulfills any active promises.
        """
        active = Repository.get_active_promises(db, agent_id=agent_id)
        fulfilled = []

        for p in active:
            # If agent made promise to someone
            if p["agent_id"] == agent_id:
                target = p["target_agent_id"]
                content_lower = p["content"].lower()

                # Rule 1: Trade or Help with target agent
                if target_agent == target and action in ["trade", "help", "talk"]:
                    Repository.update_promise_status(db, p["id"], "fulfilled")
                    p["status"] = "fulfilled"
                    fulfilled.append(p)
                    continue

                # Rule 2: Delivered/Arrived at promised location (match snake_case ID or readable name)
                if location and action in ["work", "trade", "talk"]:
                    loc_id = location.lower()
                    loc_readable = loc_id.replace("_", " ")
                    loc_parts = [p for p in loc_id.split("_") if len(p) > 2]
                    location_matched = (
                        loc_id in content_lower
                        or loc_readable in content_lower
                        or (len(loc_parts) >= 2 and loc_parts[-1] in content_lower)
                    )
                    if location_matched:
                        Repository.update_promise_status(db, p["id"], "fulfilled")
                        p["status"] = "fulfilled"
                        fulfilled.append(p)

        return fulfilled

    @staticmethod
    def expire_overdue_promises(db: Session, current_day: int) -> List[Dict[str, Any]]:
        """
        Marks active promises whose deadline_day has passed as expired.
        """
        active = Repository.get_active_promises(db)
        expired: List[Dict[str, Any]] = []
        for p in active:
            if p["deadline_day"] < current_day:
                Repository.update_promise_status(db, p["id"], "expired")
                p["status"] = "expired"
                expired.append(p)
        return expired

    @staticmethod
    def format_promises_for_prompt(active_promises: List[Dict[str, Any]], agent_id: str) -> str:
        if not active_promises:
            return "No pending promises or obligations."

        lines = []
        for p in active_promises:
            if p["agent_id"] == agent_id:
                lines.append(
                    f"- You promised {p['target_agent_id'].capitalize()}: \"{p['content']}\" (Due: Day {p['deadline_day']})"
                )
            else:
                lines.append(
                    f"- {p['agent_id'].capitalize()} promised you: \"{p['content']}\" (Due: Day {p['deadline_day']})"
                )
        return "\n".join(lines)

promise_tracker = PromiseTracker()
