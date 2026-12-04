"""Basis pengetahuan sistem pakar diagnosis jaringan."""

from .loader import (  # noqa: F401
    Conclusion,
    Fact,
    KnowledgeBase,
    KnowledgeBaseError,
    Rule,
    Symptom,
    load_knowledge_base,
)
