import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .models import DomainResult, TutorCheckpoint


@dataclass
class TutorSession:
    """Tracks a student's interactive reasoning progress through checkpoints."""
    session_id: str
    domain: str
    problem_text: str
    checkpoints: List[TutorCheckpoint]
    current_idx: int = 0
    attempts_on_current: int = 0
    completed: bool = False
    explanation_style: str = "guided"  # 'concise' | 'guided' | 'deep'
    history: List[Dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)


class InteractiveTutorManager:
    """
    Evaluates student responses against checkpoint reasoning concepts,
    adapts hints/explanations, and advances through the interactive derivation.
    """

    def __init__(self, max_sessions: int = 500, ttl_seconds: int = 3600):
        self._sessions: Dict[str, TutorSession] = {}
        self._max_sessions = max_sessions
        self._ttl_seconds = ttl_seconds

    def _prune(self) -> None:
        now = time.time()
        expired = [k for k, v in self._sessions.items() if now - v.created_at > self._ttl_seconds]
        for k in expired:
            del self._sessions[k]
        while len(self._sessions) >= self._max_sessions:
            oldest = min(self._sessions.items(), key=lambda kv: kv[1].created_at)[0]
            del self._sessions[oldest]

    def start_session(
        self,
        result: DomainResult,
        explanation_style: str = "guided",
    ) -> Optional[TutorSession]:
        self._prune()
        if not result.checkpoints:
            return None
        sid = uuid.uuid4().hex[:12]
        sess = TutorSession(
            session_id=sid,
            domain=result.domain,
            problem_text=result.problem_text,
            checkpoints=result.checkpoints,
            explanation_style=explanation_style,
            completed=False,
        )
        self._sessions[sid] = sess
        return sess

    def evaluate_response(
        self,
        session_id: str,
        student_answer: str,
        reveal_requested: bool = False,
    ) -> Dict[str, Any]:
        sess = self._sessions.get(session_id)
        if sess is None:
            raise KeyError("Tutor session not found or expired.")

        if sess.completed or sess.current_idx >= len(sess.checkpoints):
            return {
                "session_id": sess.session_id,
                "correct": True,
                "completed": True,
                "feedback": "All reasoning checkpoints are complete.",
                "revealed_step": None,
                "next_checkpoint": None,
                "unlocked_step_index": None,
            }

        cp = sess.checkpoints[sess.current_idx]
        ans_norm = self._normalize(student_answer)

        if reveal_requested:
            return self._advance(
                sess,
                cp,
                correct=False,
                feedback=f"Here is the key insight: {cp.reveal}",
                student_answer=student_answer,
            )

        is_correct, reason = self._check_answer(ans_norm, cp)
        if is_correct:
            msg = f"Spot on! {cp.reveal}" if sess.explanation_style != "concise" else cp.reveal
            return self._advance(sess, cp, correct=True, feedback=msg, student_answer=student_answer)

        sess.attempts_on_current += 1
        sess.history.append({
            "checkpoint_id": cp.checkpoint_id,
            "answer": student_answer,
            "correct": False,
        })

        # After 2 missed attempts, provide stronger scaffolding + reveal option
        if sess.attempts_on_current >= 2:
            feedback = f"{reason} Hint: {cp.hint} (You can also click 'Reveal Step' to continue.)"
        else:
            feedback = f"{reason} {cp.hint}"

        return {
            "session_id": sess.session_id,
            "correct": False,
            "completed": False,
            "attempts": sess.attempts_on_current,
            "feedback": feedback.strip(),
            "revealed_step": None,
            "next_checkpoint": cp.to_dict(),
            "unlocked_step_index": cp.step_index,
        }

    def _advance(
        self,
        sess: TutorSession,
        cp: TutorCheckpoint,
        correct: bool,
        feedback: str,
        student_answer: str,
    ) -> Dict[str, Any]:
        sess.history.append({
            "checkpoint_id": cp.checkpoint_id,
            "answer": student_answer,
            "correct": correct,
        })
        unlocked_idx = cp.step_index
        sess.current_idx += 1
        sess.attempts_on_current = 0
        if sess.current_idx >= len(sess.checkpoints):
            sess.completed = True
            next_cp = None
        else:
            next_cp = sess.checkpoints[sess.current_idx].to_dict()

        return {
            "session_id": sess.session_id,
            "correct": correct,
            "completed": sess.completed,
            "feedback": feedback,
            "revealed_step": cp.reveal,
            "unlocked_step_index": unlocked_idx,
            "next_checkpoint": next_cp,
        }

    @staticmethod
    def _normalize(text: str) -> str:
        t = (text or "").lower().strip()
        t = re.sub(r"[^a-z0-9\s\+\-\*/=<>_^&|~]+", " ", t)
        return re.sub(r"\s+", " ", t).strip()

    @staticmethod
    def _check_answer(ans_norm: str, cp: TutorCheckpoint) -> tuple[bool, str]:
        if not ans_norm:
            return False, "Please enter a brief answer or choose an option."

        for rej in cp.rejected_concepts:
            if rej.lower() in ans_norm:
                return False, "Think about avoiding unnecessary extra work here."

        tokens = set(ans_norm.split())
        for concept in cp.expected_concepts:
            c = concept.lower().strip()
            if " " in c:
                if c in ans_norm:
                    return True, "Good reasoning."
            else:
                if c in tokens or (len(c) >= 4 and c in ans_norm):
                    return True, "Good reasoning."

        return False, "Not quite what we need for this step."


# Shared singleton tutor manager
tutor_manager = InteractiveTutorManager()
