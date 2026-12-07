"""
Extensible registry for pedagogical concepts across Mathematics, Physics,
and Computer Science.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Optional

from .concepts import BUILTIN_CONCEPTS, SubjectArea, TeachingConcept


class TeachingKnowledgeRegistry:
    """In-memory extensible store of structured TeachingConcept entries."""

    def __init__(self, concepts: Optional[List[TeachingConcept]] = None) -> None:
        self._by_id: Dict[str, TeachingConcept] = {}
        self._by_alias: Dict[str, TeachingConcept] = {}
        for concept in concepts if concepts is not None else BUILTIN_CONCEPTS:
            self.register(concept)

    def register(self, concept: TeachingConcept) -> None:
        self._by_id[concept.concept_id] = concept
        self._by_alias[concept.domain.lower()] = self._by_alias.get(concept.domain.lower(), concept)
        for alias in concept.topic_aliases:
            self._by_alias[alias.lower()] = concept

    def get(self, concept_id: str) -> Optional[TeachingConcept]:
        return self._by_id.get(concept_id)

    def list_concepts(self, subject: Optional[SubjectArea] = None) -> List[TeachingConcept]:
        if subject is None:
            return list(self._by_id.values())
        return [c for c in self._by_id.values() if c.subject == subject]

    def resolve(self, domain: str, topic: str = "") -> TeachingConcept:
        """Resolves the best-matching TeachingConcept for any domain/topic pair."""
        topic_key = (topic or "").strip().lower()
        domain_key = (domain or "").strip().lower()

        if topic_key in self._by_alias:
            return self._by_alias[topic_key]

        # Partial token match on aliases without brittle global keyword hardcoding
        for alias, concept in self._by_alias.items():
            if alias and (alias in topic_key or topic_key in alias) and topic_key:
                return concept

        if domain_key in self._by_alias:
            return self._by_alias[domain_key]

        # Guaranteed generic fallback concept
        return TeachingConcept(
            concept_id=f"generic.{domain_key or 'stem'}",
            subject=SubjectArea.MATHEMATICS,
            domain=domain_key or "general",
            name_en=f"{(topic or domain or 'Problem').replace('_', ' ').title()}",
            name_he="פתרון בעיה שלב אחר שלב",
            learning_objectives_en=[
                "Understand the problem statement and identify the target unknown.",
                "Follow each verified transformation step clearly.",
                "Verify the final solution against the original problem.",
            ],
            learning_objectives_he=[
                "להבין את השאלה ולזהות את הנעלם המבוקש.",
                "לעקוב בצורה ברורה אחר כל שלב מאומת בפתרון.",
                "לוודא את הפתרון הסופי מול השאלה המקורית.",
            ],
            prior_knowledge_en=["Core foundational notation for this subject"],
            prior_knowledge_he=["סימון בסיסי בתחום"],
            explanation_strategies=["step_by_step_guided"],
            recommended_visuals=["equation_display", "equation_transform"],
            recommended_scene_templates=["title_card", "equation_display", "equation_transform", "summary_card"],
        )


@lru_cache(maxsize=1)
def get_knowledge_registry() -> TeachingKnowledgeRegistry:
    return TeachingKnowledgeRegistry()
