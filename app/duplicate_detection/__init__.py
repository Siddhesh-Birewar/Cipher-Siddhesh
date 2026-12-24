"""CIPHER Phase 5 Duplicate Detection & Incident Grouping package."""

from app.duplicate_detection.config import DuplicateDetectionConfig
from app.duplicate_detection.extraction import ExtractedSignals, detect_prompt_injection, extract_occurrence_signals
from app.duplicate_detection.geo import GazetteerGeocoder, haversine_m, locality_key
from app.duplicate_detection.matcher import CandidateRecord, PairEvaluation, RelationshipType, evaluate_pair
from app.duplicate_detection.service import (
    DuplicateDetectionRequest,
    DuplicateDetectionResponse,
    DuplicateDetectionService,
)

__all__ = [
    "CandidateRecord",
    "DuplicateDetectionConfig",
    "DuplicateDetectionRequest",
    "DuplicateDetectionResponse",
    "DuplicateDetectionService",
    "ExtractedSignals",
    "GazetteerGeocoder",
    "PairEvaluation",
    "RelationshipType",
    "detect_prompt_injection",
    "evaluate_pair",
    "extract_occurrence_signals",
    "haversine_m",
    "locality_key",
]
