"""Authorized Dynamic Admin Dashboard API for derived AI grievance intelligence."""

import json
from collections import Counter

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.db.models import GrievanceAIAnalysisRecord, GrievanceRecord
from app.failures.auth import OperatorPrincipal, require_dashboard_operator
from app.grievance_intelligence.schemas import (
    DashboardAnalysisItem,
    DashboardIntelligenceSummary,
)

router = APIRouter(prefix="/api/v1/dashboard/intelligence", tags=["dashboard-intelligence"])


@router.get("/summary", response_model=DashboardIntelligenceSummary)
async def intelligence_summary(
    request: Request,
    principal: OperatorPrincipal = Depends(require_dashboard_operator),
) -> DashboardIntelligenceSummary:
    """Return aggregate AI-derived intelligence metrics (never officer-confirmed)."""
    role = principal.role
    session_factory = request.app.state.session_factory

    async with session_factory() as session:
        g_stmt = select(GrievanceRecord)
        if role not in {"admin", "restricted_specialist"}:
            g_stmt = g_stmt.where(GrievanceRecord.sensitivity_flag.is_(False))
        grievances = (await session.execute(g_stmt)).scalars().all()
        visible_ids = {g.grievance_id for g in grievances}

        analyses = (
            await session.execute(select(GrievanceAIAnalysisRecord))
        ).scalars().all()
        visible_analyses = [a for a in analyses if a.grievance_id in visible_ids]

    latest_by_grievance: dict[str, GrievanceAIAnalysisRecord] = {}
    for a in visible_analyses:
        prev = latest_by_grievance.get(a.grievance_id)
        if prev is None or a.created_at > prev.created_at:
            latest_by_grievance[a.grievance_id] = a

    clf_dist: Counter[str] = Counter()
    grp_dist: Counter[str] = Counter()
    lang_dist: Counter[str] = Counter()
    missing_dist: Counter[str] = Counter()
    ev_avail: Counter[str] = Counter()
    processed = 0
    failed = 0
    review_req = 0

    for a in latest_by_grievance.values():
        if a.processing_status in ("COMPLETED", "REVIEW_REQUIRED"):
            processed += 1
        elif a.processing_status == "FAILED":
            failed += 1
        if a.processing_status == "REVIEW_REQUIRED" or a.human_review_status == "REVIEW_REQUIRED":
            review_req += 1
        if a.classification_status:
            clf_dist[a.classification_status] += 1
        if a.detected_language:
            lang_dist[a.detected_language] += 1
        if a.classification_result_json:
            clf_obj = json.loads(a.classification_result_json)
            grp = clf_obj.get("group_id") or "UNASSIGNED"
            grp_dist[str(grp)] += 1
        if a.missing_fields_json:
            for mf in json.loads(a.missing_fields_json):
                missing_dist[str(mf)] += 1
        if a.evidence_references_json:
            refs = json.loads(a.evidence_references_json)
            ev_avail["with_evidence" if refs else "without_evidence"] += 1

    return DashboardIntelligenceSummary(
        total_grievances=len(grievances),
        ai_processed_grievances=processed,
        pending_grievances=max(0, len(grievances) - processed - failed),
        failed_processing=failed,
        human_review_required=review_req,
        classification_distribution=dict(clf_dist),
        group_distribution=dict(grp_dist),
        language_distribution=dict(lang_dist),
        missing_information_distribution=dict(missing_dist),
        evidence_availability=dict(ev_avail),
    )


@router.get("/analyses", response_model=list[DashboardAnalysisItem])
async def list_analyses(
    request: Request,
    principal: OperatorPrincipal = Depends(require_dashboard_operator),
    limit: int = 50,
) -> list[DashboardAnalysisItem]:
    """Return derived AI-analysis records, excluding sensitive cases for unrestricted roles."""
    role = principal.role
    session_factory = request.app.state.session_factory

    async with session_factory() as session:
        g_stmt = select(GrievanceRecord)
        if role not in {"admin", "restricted_specialist"}:
            g_stmt = g_stmt.where(GrievanceRecord.sensitivity_flag.is_(False))
        visible_ids = {g.grievance_id for g in (await session.execute(g_stmt)).scalars().all()}

        stmt = (
            select(GrievanceAIAnalysisRecord)
            .order_by(GrievanceAIAnalysisRecord.created_at.desc())
            .limit(max(1, min(200, limit)))
        )
        rows = (await session.execute(stmt)).scalars().all()

    items: list[DashboardAnalysisItem] = []
    for r in rows:
        if r.grievance_id not in visible_ids:
            continue
        items.append(
            DashboardAnalysisItem(
                analysis_id=r.analysis_id,
                grievance_id=r.grievance_id,
                model_name=r.model_name,
                model_version=r.model_version,
                prompt_version=r.prompt_version,
                taxonomy_version=r.taxonomy_version,
                detected_language=r.detected_language,
                structured_summary=r.structured_summary,
                classification_status=r.classification_status,
                processing_status=r.processing_status,
                human_review_status=r.human_review_status,
                is_officer_confirmed=False,
                incident_facts=json.loads(r.incident_facts_json) if r.incident_facts_json else {},
                classification_result=json.loads(r.classification_result_json) if r.classification_result_json else {},
                missing_fields=json.loads(r.missing_fields_json) if r.missing_fields_json else [],
                evidence_references=json.loads(r.evidence_references_json) if r.evidence_references_json else [],
            )
        )
    return items
