"""Universal Evidence Extraction Engines: PyMuPDF (PDF), Tesseract OCR (Images/Scanned PDFs), and Faster Whisper (Audio)."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ai_runtime.whisper_service import WhisperSmallService
from app.config import Settings
from app.intake.language_detector import detect_text_language

REQUIRED_OCR_LANGUAGES = ("eng", "hin", "mar")
_MIN_NATIVE_PDF_CHARS_PER_PAGE = 20
_LOW_OCR_CONFIDENCE_THRESHOLD = 45.0


class ExtractionError(RuntimeError):
    """Controlled, safe extraction failure with machine-readable error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(slots=True)
class ExtractionOutput:
    extraction_type: str
    processing_status: str  # EXTRACTED | NEEDS_REVIEW | FAILED | UNSUPPORTED
    engine_name: str | None = None
    engine_version: str | None = None
    detected_language: str | None = None
    language_probability: float | None = None
    ocr_confidence: float | None = None
    extracted_text: str = ""
    page_metadata: list[dict[str, Any]] = field(default_factory=list)
    audio_segments: list[dict[str, Any]] = field(default_factory=list)
    safe_error_code: str | None = None
    safe_error_message: str | None = None


def classify_extraction_type(mime_type: str, filename: str) -> str:
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    ext = Path(filename or "").suffix.lower()
    if mime == "application/pdf" or ext == ".pdf":
        return "pdf"
    if mime.startswith("image/") or ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}:
        return "image"
    if mime.startswith("audio/") or ext in {".ogg", ".oga", ".opus", ".mp3", ".wav", ".m4a", ".flac", ".webm"}:
        return "audio"
    if mime.startswith("video/") or ext in {".mp4", ".mov", ".avi", ".mkv"}:
        return "video"
    return "unsupported"


def resolve_tesseract_executable(configured_cmd: str = "") -> str | None:
    if configured_cmd and Path(configured_cmd).exists():
        return configured_cmd
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def resolve_tessdata_dir(configured_dir: str = "") -> str | None:
    if configured_dir and Path(configured_dir).exists():
        return str(Path(configured_dir).resolve())
    local_td = Path("./storage/tessdata")
    if local_td.exists() and any(local_td.glob("*.traineddata")):
        return str(local_td.resolve())
    return None


def inspect_tesseract_capabilities(settings: Settings) -> dict[str, Any]:
    exe = resolve_tesseract_executable(settings.tesseract_cmd)
    if not exe:
        return {"available": False, "executable": None, "version": None, "languages": [], "tessdata_dir": None}

    td = resolve_tessdata_dir(settings.tessdata_dir)
    env = os.environ.copy()
    if td:
        env["TESSDATA_PREFIX"] = td

    version_str = None
    try:
        v_res = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5, env=env)
        first_line = (v_res.stdout or v_res.stderr or "").splitlines()[0:1]
        version_str = first_line[0].strip() if first_line else None
    except Exception:
        version_str = None

    langs: list[str] = []
    try:
        l_res = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=5, env=env)
        for line in (l_res.stdout or "").splitlines():
            item = line.strip()
            if item and not item.lower().startswith("list of available languages"):
                langs.append(item)
    except Exception:
        langs = []

    return {
        "available": True,
        "executable": exe,
        "version": version_str,
        "languages": langs,
        "tessdata_dir": td,
    }


def _select_ocr_languages(installed: list[str]) -> str:
    chosen = [lang for lang in REQUIRED_OCR_LANGUAGES if lang in installed]
    if not chosen:
        if "eng" in installed:
            return "eng"
        raise ExtractionError("OCR_LANGUAGE_PACK_MISSING", "Required Tesseract language packs (eng/hin/mar) are not installed.")
    return "+".join(chosen)


def _ocr_pil_image(img: Any, settings: Settings, caps: dict[str, Any]) -> tuple[str, float | None, str]:
    import pytesseract
    from PIL import Image

    if not caps["available"] or not caps["executable"]:
        raise ExtractionError("OCR_ENGINE_UNAVAILABLE", "Tesseract OCR executable is not installed.")

    pytesseract.pytesseract.tesseract_cmd = caps["executable"]
    lang_arg = _select_ocr_languages(caps["languages"])
    td = caps.get("tessdata_dir")
    if td:
        os.environ["TESSDATA_PREFIX"] = td
    config = ""

    if img.mode not in {"RGB", "L"}:
        img = img.convert("RGB")

    data = pytesseract.image_to_data(img, lang=lang_arg, config=config, output_type=pytesseract.Output.DICT)
    words: list[str] = []
    confs: list[float] = []
    for text_val, conf_val in zip(data.get("text", []), data.get("conf", [])):
        t = str(text_val or "").strip()
        try:
            c = float(conf_val)
        except (TypeError, ValueError):
            c = -1.0
        if t:
            words.append(t)
        if c >= 0:
            confs.append(c)

    extracted = pytesseract.image_to_string(img, lang=lang_arg, config=config).strip()
    mean_conf = round(sum(confs) / len(confs), 2) if confs else None
    return extracted, mean_conf, lang_arg


def extract_image_bytes(data: bytes, settings: Settings) -> ExtractionOutput:
    from PIL import Image, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = settings.evidence_max_image_pixels
    try:
        with Image.open(io.BytesIO(data)) as verify_img:
            verify_img.verify()
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            if width > settings.evidence_max_image_dimension or height > settings.evidence_max_image_dimension:
                raise ExtractionError("IMAGE_DIMENSIONS_EXCEEDED", "Image dimensions exceed maximum allowed limits.")
            if width * height > settings.evidence_max_image_pixels:
                raise ExtractionError("DECOMPRESSION_BOMB", "Image pixel count exceeds maximum allowed limits.")

            caps = inspect_tesseract_capabilities(settings)
            text, conf, lang_arg = _ocr_pil_image(img, settings, caps)
    except Image.DecompressionBombError as exc:
        raise ExtractionError("DECOMPRESSION_BOMB", "Rejected potential decompression bomb image.") from exc
    except ExtractionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ExtractionError("CORRUPT_IMAGE", "Unable to decode image attachment safely.") from exc

    status_val = "EXTRACTED" if text and (conf is None or conf >= _LOW_OCR_CONFIDENCE_THRESHOLD) else "NEEDS_REVIEW"
    lang_info = detect_text_language(text) if text else None
    detected_doc_lang = lang_info.source_language if (lang_info and not lang_info.is_ambiguous) else lang_arg
    return ExtractionOutput(
        extraction_type="image",
        processing_status=status_val,
        engine_name="tesseract",
        engine_version=caps.get("version"),
        detected_language=detected_doc_lang,
        language_probability=lang_info.confidence if lang_info else None,
        ocr_confidence=conf,
        extracted_text=text,
        page_metadata=[
            {
                "page_number": 1,
                "method": "ocr",
                "languages_used": lang_arg.split("+"),
                "detected_language": detected_doc_lang,
                "detected_languages": lang_info.detected_languages if lang_info else [],
                "ocr_confidence": conf,
                "char_count": len(text),
            }
        ],
    )


def extract_pdf_bytes(data: bytes, settings: Settings) -> ExtractionOutput:
    import pymupdf as fitz
    from PIL import Image

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ExtractionError("CORRUPT_PDF", "Unable to open PDF document.") from exc

    try:
        if getattr(doc, "needs_pass", False) or getattr(doc, "is_encrypted", False):
            raise ExtractionError("PASSWORD_PROTECTED_PDF", "PDF is password-protected and cannot be extracted automatically.")

        total_pages = len(doc)
        if total_pages == 0:
            raise ExtractionError("EMPTY_PDF", "PDF document contains zero pages.")
        if total_pages > settings.evidence_max_pdf_pages:
            raise ExtractionError(
                "PDF_PAGE_LIMIT_EXCEEDED",
                f"PDF page count ({total_pages}) exceeds limit ({settings.evidence_max_pdf_pages}).",
            )

        page_texts: list[str] = []
        page_meta: list[dict[str, Any]] = []
        ocr_confs: list[float] = []
        used_ocr = False
        caps: dict[str, Any] | None = None
        langs_used: set[str] = set()

        for page_idx in range(total_pages):
            page = doc[page_idx]
            native_text = (page.get_text("text", sort=True) or "").strip()
            non_ws = len("".join(native_text.split()))

            if non_ws >= _MIN_NATIVE_PDF_CHARS_PER_PAGE:
                p_lang = detect_text_language(native_text)
                if not p_lang.is_ambiguous:
                    langs_used.add(p_lang.source_language)
                page_texts.append(f"[Page {page_idx + 1}]\n{native_text}")
                page_meta.append(
                    {
                        "page_number": page_idx + 1,
                        "method": "native",
                        "detected_language": p_lang.source_language if not p_lang.is_ambiguous else None,
                        "detected_languages": p_lang.detected_languages if not p_lang.is_ambiguous else [],
                        "char_count": len(native_text),
                    }
                )
            else:
                if caps is None:
                    caps = inspect_tesseract_capabilities(settings)
                if not caps["available"]:
                    if native_text:
                        page_texts.append(f"[Page {page_idx + 1}]\n{native_text}")
                    page_meta.append(
                        {
                            "page_number": page_idx + 1,
                            "method": "native_insufficient_ocr_unavailable",
                            "char_count": len(native_text),
                        }
                    )
                    continue

                used_ocr = True
                pix = page.get_pixmap(dpi=200)
                if pix.width > settings.evidence_max_image_dimension or pix.height > settings.evidence_max_image_dimension:
                    raise ExtractionError("IMAGE_DIMENSIONS_EXCEEDED", "Rendered PDF page exceeds dimension limits.")
                if pix.width * pix.height > settings.evidence_max_image_pixels:
                    raise ExtractionError("DECOMPRESSION_BOMB", "Rendered PDF page exceeds pixel limits.")

                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                ocr_text, conf, lang_arg = _ocr_pil_image(img, settings, caps)
                langs_used.update(lang_arg.split("+"))
                if conf is not None:
                    ocr_confs.append(conf)
                combined = ocr_text or native_text
                p_lang = detect_text_language(combined) if combined else None
                if p_lang and not p_lang.is_ambiguous:
                    langs_used.add(p_lang.source_language)
                if combined:
                    page_texts.append(f"[Page {page_idx + 1}]\n{combined}")
                page_meta.append(
                    {
                        "page_number": page_idx + 1,
                        "method": "ocr_fallback",
                        "languages_used": lang_arg.split("+"),
                        "detected_language": p_lang.source_language if (p_lang and not p_lang.is_ambiguous) else None,
                        "detected_languages": p_lang.detected_languages if (p_lang and not p_lang.is_ambiguous) else [],
                        "ocr_confidence": conf,
                        "char_count": len(combined),
                    }
                )

        full_text = "\n\n".join(page_texts).strip()
        mean_ocr = round(sum(ocr_confs) / len(ocr_confs), 2) if ocr_confs else None
        engine_name = "pymupdf+tesseract" if used_ocr else "pymupdf"
        engine_version = f"PyMuPDF {getattr(fitz, 'VersionBind', 'unknown')}"
        if used_ocr and caps and caps.get("version"):
            engine_version = f"{engine_version}; {caps['version']}"

        if not full_text or (mean_ocr is not None and mean_ocr < _LOW_OCR_CONFIDENCE_THRESHOLD):
            status_val = "NEEDS_REVIEW"
        else:
            status_val = "EXTRACTED"

        return ExtractionOutput(
            extraction_type="pdf",
            processing_status=status_val,
            engine_name=engine_name,
            engine_version=engine_version,
            detected_language="+".join(sorted(langs_used)) if langs_used else None,
            ocr_confidence=mean_ocr,
            extracted_text=full_text,
            page_metadata=page_meta,
        )
    finally:
        doc.close()


def extract_audio_bytes(
    data: bytes,
    mime_type: str,
    filename: str,
    settings: Settings,
    whisper_service: WhisperSmallService,
) -> ExtractionOutput:
    ext = Path(filename or "").suffix.lower()
    if ext in {".ogg", ".oga", ".opus", ".mp3", ".wav", ".m4a", ".flac", ".webm"}:
        suffix = ext
    elif "ogg" in (mime_type or "").lower() or "opus" in (mime_type or "").lower():
        suffix = ".ogg"
    elif "wav" in (mime_type or "").lower():
        suffix = ".wav"
    else:
        suffix = ".mp3"

    tmp_path: Path | None = None
    try:
        model = whisper_service._get_or_load_model()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)

        segments_iter, info = model.transcribe(
            str(tmp_path),
            beam_size=1,
            vad_filter=whisper_service._vad_filter,
        )
        duration = float(getattr(info, "duration", 0.0) or 0.0)
        if duration > settings.evidence_max_audio_seconds:
            raise ExtractionError(
                "AUDIO_DURATION_EXCEEDED",
                f"Audio duration ({duration:.1f}s) exceeds limit ({settings.evidence_max_audio_seconds}s).",
            )

        segments: list[dict[str, Any]] = []
        text_parts: list[str] = []
        for seg in segments_iter:
            txt = (seg.text or "").strip()
            segments.append(
                {
                    "start": round(float(seg.start), 2),
                    "end": round(float(seg.end), 2),
                    "text": txt,
                }
            )
            if txt:
                text_parts.append(txt)

        transcript = " ".join(text_parts).strip()
        lang = getattr(info, "language", None)
        prob = getattr(info, "language_probability", None)
        prob_val = round(float(prob), 4) if prob is not None else None

        if not transcript:
            return ExtractionOutput(
                extraction_type="audio",
                processing_status="NEEDS_REVIEW",
                engine_name="faster-whisper-small-int8",
                engine_version="small/cpu/int8/threads=4",
                detected_language=str(lang) if lang else None,
                language_probability=prob_val,
                extracted_text="",
                audio_segments=segments,
                safe_error_code="NO_SPEECH_DETECTED",
                safe_error_message="No speech detected in audio attachment.",
            )

        return ExtractionOutput(
            extraction_type="audio",
            processing_status="EXTRACTED",
            engine_name="faster-whisper-small-int8",
            engine_version="small/cpu/int8/threads=4",
            detected_language=str(lang) if lang else None,
            language_probability=prob_val,
            extracted_text=transcript,
            audio_segments=segments,
        )
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("AUDIO_TRANSCRIPTION_FAILED", f"Audio decoding/transcription failed: {type(exc).__name__}") from exc
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
