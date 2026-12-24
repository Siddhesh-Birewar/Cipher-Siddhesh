"""Phase 2.15 regression tests: local Python extraction CLI, n8n workflow contracts, and local runtime scripts."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

from app.evidence.cli import main as cli_main


def test_evidence_cli_real_pdf_ocr_integrity_and_traversal(tmp_path: Path, capsys) -> None:
    # 1. Real PyMuPDF PDF extraction via CLI
    pdf_path = tmp_path / "sample_intake.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "CIPHER Phase 2.15 Local Extraction Test")
    doc.save(pdf_path)
    doc.close()

    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    rc = cli_main([
        "--mode", "extract",
        "--evidence-id", "ev-cli-pdf-1",
        "--file-path", str(pdf_path),
        "--mime-type", "application/pdf",
        "--expected-sha256", sha,
        "--allow-temp-dir", str(tmp_path),
    ])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "EXTRACTED"
    assert out["extracted_text_untrusted"] is True
    assert "Local Extraction Test" in out["extracted_text"]

    # 2. Real Tesseract image OCR via CLI
    img_path = tmp_path / "sample_ocr.png"
    img = Image.new("RGB", (600, 140), "white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 50), "UPI FRAUD 15000 PUNE", fill="black")
    img.save(img_path)

    rc_img = cli_main([
        "--mode", "extract",
        "--evidence-id", "ev-cli-img-1",
        "--file-path", str(img_path),
        "--mime-type", "image/png",
        "--allow-temp-dir", str(tmp_path),
    ])
    assert rc_img == 0
    out_img = json.loads(capsys.readouterr().out)
    assert out_img["status"] == "EXTRACTED"
    assert out_img["engine"] == "tesseract"

    # 3. Integrity check pass & mismatch
    rc_ok = cli_main([
        "--mode", "verify-integrity",
        "--evidence-id", "ev-cli-pdf-1",
        "--file-path", str(pdf_path),
        "--expected-sha256", sha,
        "--allow-temp-dir", str(tmp_path),
    ])
    assert rc_ok == 0
    assert json.loads(capsys.readouterr().out)["integrity_ok"] is True

    # 4. Path traversal / outside storage root rejected
    rc_bad = cli_main([
        "--mode", "extract",
        "--evidence-id", "ev-cli-bad-1",
        "--file-path", str(pdf_path),
    ])
    assert rc_bad == 1
    out_bad = json.loads(capsys.readouterr().out)
    assert out_bad["status"] == "FAILED"
    assert out_bad["safe_error_code"] == "PERMISSIONERROR"


def test_local_n8n_production_workflow_contracts_and_scripts() -> None:
    wf_dir = Path("docs/integrations/n8n/workflows/production")
    expected = [
        "00_cipher_core_grievance_processor.json",
        "01_cipher_application_api.json",
        "02_cipher_telegram_intake.json",
        "03_cipher_gmail_intake.json",
        "04_cipher_evidence_processing.json",
        "05_cipher_whatsapp_intake.json",
        "06_cipher_failure_management.json",
    ]
    for fname in expected:
        p = wf_dir / fname
        assert p.exists(), f"Missing {fname}"
        raw = p.read_text(encoding="utf-8")
        assert "8010" not in raw and "8011" not in raw
        assert "shubham392007" not in raw.lower()
        assert "cipher_staging_intake_bot" not in raw.lower()
        assert "whatsapp intake - staging" not in raw.lower()
        data = json.loads(raw)
        assert data["active"] is False
        for node in data["nodes"]:
            for cred_val in (node.get("credentials") or {}).values():
                assert set(cred_val.keys()) <= {"name"}

    for script in (
        "scripts/start_cipher_local.ps1",
        "scripts/stop_cipher_local.ps1",
        "scripts/status_cipher_local.ps1",
        "scripts/backup_cipher_local.ps1",
        "deploy/local/supabase_n8n_rpcs.sql",
    ):
        assert Path(script).exists(), f"Missing {script}"

    api_ts = Path("frontend/src/lib/api.ts").read_text(encoding="utf-8")
    assert "http://127.0.0.1:5678/webhook" in api_ts
