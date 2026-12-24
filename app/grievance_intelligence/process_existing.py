"""CLI runner for historical grievance AI processing using offline Qwen3 8B."""

import argparse
import asyncio
import json

from app.ai_runtime.model_manager import AIRuntimeManager
from app.classification.classifier import CrimeClassifier
from app.classification.taxonomy_loader import load_taxonomy_bundle
from app.config import get_settings
from app.db.database import create_engine_and_sessionmaker
from app.grievance_intelligence.processor import HistoricalGrievanceProcessor


async def _run(args: argparse.Namespace) -> None:
    cfg = get_settings()
    engine, session_factory = create_engine_and_sessionmaker(cfg.database_url)
    bundle = load_taxonomy_bundle(cfg.taxonomy_dir, cfg.reports_dir)
    classifier = CrimeClassifier(taxonomy_bundle=bundle)
    ai_runtime = AIRuntimeManager(cfg)

    processor = HistoricalGrievanceProcessor(
        session_factory=session_factory,
        ai_runtime=ai_runtime,
        classifier=classifier,
        taxonomy_version=bundle.taxonomy_version,
    )

    grievance_ids = [g.strip() for g in args.grievance_ids.split(",") if g.strip()] if args.grievance_ids else None

    try:
        if args.dry_run:
            report = await processor.dry_run(
                grievance_ids=grievance_ids,
                include_restricted=args.include_restricted,
            )
            print(json.dumps(report.model_dump(), indent=2))
            return

        if not await ai_runtime.ollama.check_model_installed():
            raise SystemExit("ERROR: Ollama qwen3:8b is not available locally. Aborting without substituting another LLM.")

        batch_report = await processor.process_batch(
            limit=args.limit,
            grievance_ids=grievance_ids,
            reprocess=args.reprocess,
            include_restricted=args.include_restricted,
            retry_failed_only=args.retry_failed,
        )
        print(json.dumps(batch_report.model_dump(), indent=2))
    finally:
        await ai_runtime.close()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="CIPHER Offline Historical Grievance Intelligence Runner")
    parser.add_argument("--dry-run", action="store_true", help="Inspect eligible grievances without running LLM")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of eligible records to process")
    parser.add_argument("--resume", action="store_true", help="Resume processing remaining eligible records")
    parser.add_argument("--reprocess", action="store_true", help="Force reprocessing even if hash/version matches")
    parser.add_argument("--retry-failed", action="store_true", help="Retry only records with FAILED analysis status")
    parser.add_argument("--include-restricted", action="store_true", help="Explicitly allow restricted/sensitive records")
    parser.add_argument("--grievance-ids", type=str, default=None, help="Comma-separated grievance IDs to filter")
    args = parser.parse_args()
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
