"""FastAPI router for post-registration /api/v1/classification/predict contract."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.classification.classifier import ClassificationResult

router = APIRouter(prefix="/api/v1/classification", tags=["classification"])


class ClassificationPredictRequest(BaseModel):
    """Formal post-registration classification request contract."""

    request_id: str = Field(min_length=1)
    grievance_id: str = Field(min_length=1)
    complaint_text: str = Field(min_length=1)
    taxonomy_version: str = Field(min_length=1)
    detected_language: str = Field(default="English")


class ClassificationPredictResponse(BaseModel):
    request_id: str
    grievance_id: str
    result: ClassificationResult


@router.post("/predict", response_model=ClassificationPredictResponse)
async def predict_classification(
    payload: ClassificationPredictRequest,
    request: Request,
) -> ClassificationPredictResponse:
    """Run formal crime classification for a registered grievance."""
    classifier = request.app.state.crime_classifier
    result = classifier.classify(
        payload.complaint_text,
        detected_language=payload.detected_language,
    )
    return ClassificationPredictResponse(
        request_id=payload.request_id,
        grievance_id=payload.grievance_id,
        result=result,
    )
