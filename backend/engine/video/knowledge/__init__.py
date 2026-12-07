"""Teaching Knowledge Layer for Mathematics, Physics, and Computer Science."""

from .concepts import SubjectArea, TeachingConcept
from .registry import TeachingKnowledgeRegistry, get_knowledge_registry

__all__ = [
    "SubjectArea",
    "TeachingConcept",
    "TeachingKnowledgeRegistry",
    "get_knowledge_registry",
]
