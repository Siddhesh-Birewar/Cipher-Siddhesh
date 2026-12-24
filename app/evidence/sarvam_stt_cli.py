"""Chunked online Sarvam STT (saaras:v3) CLI for audio evidence longer than 30s."""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import wave

import av
import httpx

from app.config import get_settings

_EVIDENCE_ID_RE = re.compile(r"^ev_[A-Za-z0-9_:-]{3,120}$")


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe audio evidence via online Sarvam STT (chunked <=25s).")
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--storage-key", required=True)
    parser.add_argument("--language-code", default="")
    args = parser.parse_args()

    if not _EVIDENCE_ID_RE.match(args.evidence_id):
        print(json.dumps({"status": "ERROR", "error": "invalid_evidence_id"}))
        return 1

    settings = get_settings()
    supa_url = (settings.supabase_url or "").rstrip("/")
    supa_key = settings.supabase_secret_key.get_secret_value() if settings.supabase_secret_key else ""
    stt_key = settings.get_sarvam_stt_key() or ""
    if not supa_url or not supa_key or not stt_key:
        print(json.dumps({"status": "ERROR", "error": "missing_supabase_or_sarvam_stt_config"}))
        return 1

    dl = httpx.get(
        f"{supa_url}/storage/v1/object/cipher-evidence-originals/{args.storage_key.lstrip('/')}",
        headers={"Authorization": f"Bearer {supa_key}", "apikey": supa_key},
        timeout=20,
    )
    dl.raise_for_status()

    container = av.open(io.BytesIO(dl.content))
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    pcm = bytearray()
    for frame in container.decode(audio=0):
        for rf in resampler.resample(frame):
            pcm.extend(bytes(rf.planes[0]))

    chunk_bytes = 16000 * 25 * 2  # 25s @ 16kHz 16-bit mono
    transcripts: list[str] = []
    detected_lang = args.language_code or "en-IN"
    chunks_count = 0

    for idx in range(0, max(1, len(pcm)), chunk_bytes):
        segment = pcm[idx : idx + chunk_bytes]
        if len(segment) < 3200:  # skip <0.1s trailing silence
            continue
        chunks_count += 1
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(segment)
        data = {"model": "saaras:v3"}
        if args.language_code:
            data["language_code"] = args.language_code
        resp = httpx.post(
            "https://api.sarvam.ai/speech-to-text",
            headers={"api-subscription-key": stt_key},
            files={"file": (f"chunk_{chunks_count}.wav", buf.getvalue(), "audio/wav")},
            data=data,
            timeout=30,
        )
        resp.raise_for_status()
        body = resp.json()
        txt = str(body.get("transcript") or "").strip()
        if txt:
            transcripts.append(txt)
        if body.get("language_code") and chunks_count == 1:
            detected_lang = str(body["language_code"])

    print(
        json.dumps(
            {
                "status": "OK",
                "evidence_id": args.evidence_id,
                "transcript": " ".join(transcripts).strip(),
                "language_code": detected_lang,
                "chunks": chunks_count,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
