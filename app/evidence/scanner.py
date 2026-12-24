"""Malware & file-safety scanner for uploaded evidence."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import os
import re
import shutil
import struct
from typing import Literal, Protocol, runtime_checkable

_EICAR_SIG = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"
_UTF8_BOM = b"\xef\xbb\xbf"
_ASCII_WS = frozenset(b" \t\r\n\f\v")

_EXECUTABLE_PREFIXES: tuple[tuple[bytes, str], ...] = (
    (b"MZ", "Windows PE executable"),
    (b"\x7fELF", "Linux ELF executable"),
    (b"\xfe\xed\xfa\xce", "Mach-O 32-bit executable"),
    (b"\xce\xfa\xed\xfe", "Mach-O 32-bit executable"),
    (b"\xfe\xed\xfa\xcf", "Mach-O 64-bit executable"),
    (b"\xcf\xfa\xed\xfe", "Mach-O 64-bit executable"),
    (b"\xca\xfe\xba\xbe", "Mach-O fat binary or Java bytecode"),
    (b"#!", "Executable script shebang"),
)

_SCRIPT_HTML_PREFIXES: tuple[bytes, ...] = (
    b"<script",
    b"<!doctype html",
    b"<html",
    b"<svg",
    b"javascript:",
)

_MP3_FRAME_SYNCS = (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xfa")

AVScanStatus = Literal["clean", "infected", "error"]
ScanStatus = Literal["clean", "infected", "rejected", "unverified", "scanner_unavailable"]


@dataclass(slots=True)
class AVScanResult:
    """Result returned by a real antivirus engine."""

    status: AVScanStatus
    signature: str | None = None
    error: str | None = None


@runtime_checkable
class AntivirusEngine(Protocol):
    """Pluggable interface for a real antivirus scanning backend."""

    engine_name: str

    async def scan_bytes(self, data: bytes) -> AVScanResult:
        """Scan raw file bytes and return clean, infected, or error."""
        ...


@dataclass(slots=True)
class ScanResult:
    """Outcome of static/magic validation and optional antivirus scanning."""

    clean: bool
    status: str  # "clean" | "infected" | "rejected" | "unverified" | "scanner_unavailable"
    reason: str | None = None
    scanner_engine: str = "signature_only"
    antivirus_verified: bool = False


def _strip_bom_and_leading_ws(data: bytes, limit: int = 128) -> bytes:
    """Skip leading UTF-8 BOMs and ASCII whitespace without copying the whole payload."""
    offset = 0
    n = len(data)
    while offset < n:
        if data.startswith(_UTF8_BOM, offset):
            offset += len(_UTF8_BOM)
        elif data[offset] in _ASCII_WS:
            offset += 1
        else:
            break
    return data[offset : offset + limit]


def _normalize_mime(mime_type: str | None) -> str:
    if not mime_type:
        return ""
    return mime_type.split(";", 1)[0].strip().lower()


_CLAM_OK_RE = re.compile(r"^(?:stream|stdin):\s+OK$")
_CLAM_FOUND_RE = re.compile(r"^(?:stream|stdin):\s+(.+?)\s+FOUND$")
_CLAM_MAX_RESPONSE_BYTES = 8192


async def _read_clam_reply(reader: asyncio.StreamReader) -> bytes:
    """Read a bounded clamd reply through its NUL terminator or EOF."""
    buf = bytearray()
    while len(buf) < _CLAM_MAX_RESPONSE_BYTES:
        chunk = await reader.read(min(4096, _CLAM_MAX_RESPONSE_BYTES - len(buf)))
        if not chunk:
            break
        nul_idx = chunk.find(b"\x00")
        if nul_idx != -1:
            buf.extend(chunk[: nul_idx + 1])
            break
        buf.extend(chunk)
    return bytes(buf)


def _parse_clam_response(raw_response: str) -> AVScanResult:
    text = raw_response.strip().rstrip("\x00").strip()
    if not text:
        return AVScanResult(status="error", error="ClamAV returned an empty response.")
    if text.endswith("ERROR"):
        return AVScanResult(status="error", error="ClamAV reported a scan error.")
    if _CLAM_OK_RE.fullmatch(text):
        return AVScanResult(status="clean")
    found_match = _CLAM_FOUND_RE.fullmatch(text)
    if found_match is not None:
        signature = found_match.group(1).strip()
        return AVScanResult(status="infected", signature=signature or "unknown")
    return AVScanResult(status="error", error="ClamAV returned an unexpected or error response.")


def _parse_port(raw_port: str | None, default: int = 3310) -> int | None:
    if raw_port is None or not raw_port.strip():
        return default
    try:
        port = int(raw_port.strip())
    except ValueError:
        return None
    if 1 <= port <= 65535:
        return port
    return None


class ClamAVEngine:
    """ClamAV adapter supporting clamd INSTREAM (Unix/TCP) or clamscan binary."""

    engine_name: str = "clamav"

    def __init__(
        self,
        *,
        unix_socket: str | None = None,
        host: str | None = None,
        port: int | None = None,
        clamscan_path: str | None = None,
        timeout_seconds: float = 30.0,
        chunk_size: int = 65536,
    ) -> None:
        env_socket = os.getenv("CLAMD_UNIX_SOCKET")
        env_host = os.getenv("CLAMD_HOST")
        env_port = os.getenv("CLAMD_PORT")

        self._unix_socket = (unix_socket if unix_socket is not None else env_socket or "").strip() or None
        self._host = (host if host is not None else env_host or "").strip() or None
        if port is not None:
            self._port: int | None = port if 1 <= port <= 65535 else None
        else:
            self._port = _parse_port(env_port, default=3310)
        self._clamscan_path = clamscan_path
        self._timeout_seconds = max(0.1, float(timeout_seconds))
        self._chunk_size = max(1024, int(chunk_size))

    async def check_readiness(self) -> tuple[bool, str]:
        """Verify live ClamAV daemon (zPING -> PONG\\x00) or clamscan binary (--version)."""
        if self._unix_socket is not None:
            return await self._ping_clamd_unix()
        if self._host is not None:
            return await self._ping_clamd_tcp()
        return await self._check_clamscan_version()

    async def _ping_clamd_unix(self) -> tuple[bool, str]:
        assert self._unix_socket is not None
        try:
            async def _run() -> bytes:
                reader, writer = await asyncio.open_unix_connection(self._unix_socket)
                try:
                    writer.write(b"zPING\x00")
                    await writer.drain()
                    return await _read_clam_reply(reader)
                finally:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        pass

            reply = await asyncio.wait_for(_run(), timeout=self._timeout_seconds)
            if reply == b"PONG\x00":
                return True, "clamd_unix_ready"
            return False, "clamd_unix_unexpected_response"
        except TimeoutError:
            return False, "clamd_unix_timeout"
        except OSError:
            return False, "clamd_unix_unreachable"

    async def _ping_clamd_tcp(self) -> tuple[bool, str]:
        assert self._host is not None
        if self._port is None:
            return False, "invalid_clamd_port"
        try:
            async def _run() -> bytes:
                reader, writer = await asyncio.open_connection(self._host, self._port)
                try:
                    writer.write(b"zPING\x00")
                    await writer.drain()
                    return await _read_clam_reply(reader)
                finally:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        pass

            reply = await asyncio.wait_for(_run(), timeout=self._timeout_seconds)
            if reply == b"PONG\x00":
                return True, "clamd_tcp_ready"
            return False, "clamd_tcp_unexpected_response"
        except TimeoutError:
            return False, "clamd_tcp_timeout"
        except OSError:
            return False, "clamd_tcp_unreachable"

    async def _check_clamscan_version(self) -> tuple[bool, str]:
        binary = self._clamscan_path if self._clamscan_path is not None else shutil.which("clamscan")
        if not binary or not os.path.isfile(binary):
            return False, "not_configured_or_unavailable"
        proc: asyncio.subprocess.Process | None = None
        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                "--version",
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(proc.communicate(), timeout=self._timeout_seconds)
        except TimeoutError:
            if proc is not None and proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                try:
                    await proc.wait()
                except OSError:
                    pass
            return False, "clamscan_timeout"
        except OSError:
            return False, "clamscan_exec_error"
        if proc.returncode == 0:
            return True, "clamscan_ready"
        return False, f"clamscan_exit_{proc.returncode}"

    async def scan_bytes(self, data: bytes) -> AVScanResult:
        """Scan bytes via configured clamd socket or local clamscan binary."""
        if self._unix_socket is not None:
            return await self._scan_via_clamd_unix(data)
        if self._host is not None:
            return await self._scan_via_clamd_tcp(data)
        return await self._scan_via_clamscan(data)

    async def _scan_via_clamd_unix(self, data: bytes) -> AVScanResult:
        assert self._unix_socket is not None
        try:
            async def _run() -> AVScanResult:
                reader, writer = await asyncio.open_unix_connection(self._unix_socket)
                return await self._instream(reader, writer, data)

            return await asyncio.wait_for(_run(), timeout=self._timeout_seconds)
        except TimeoutError:
            return AVScanResult(status="error", error="ClamAV Unix socket scan timed out.")
        except OSError:
            return AVScanResult(status="error", error="ClamAV daemon is unreachable via Unix socket.")

    async def _scan_via_clamd_tcp(self, data: bytes) -> AVScanResult:
        assert self._host is not None
        if self._port is None:
            return AVScanResult(status="error", error="Invalid CLAMD_PORT configuration.")
        try:
            async def _run() -> AVScanResult:
                reader, writer = await asyncio.open_connection(self._host, self._port)
                return await self._instream(reader, writer, data)

            return await asyncio.wait_for(_run(), timeout=self._timeout_seconds)
        except TimeoutError:
            return AVScanResult(status="error", error="ClamAV TCP scan timed out.")
        except OSError:
            return AVScanResult(status="error", error="ClamAV daemon is unreachable via TCP.")

    async def _instream(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        data: bytes,
    ) -> AVScanResult:
        try:
            writer.write(b"zINSTREAM\x00")
            view = memoryview(data)
            for offset in range(0, len(view), self._chunk_size):
                chunk = view[offset : offset + self._chunk_size]
                writer.write(struct.pack("!I", len(chunk)))
                writer.write(chunk)
                await writer.drain()
            writer.write(struct.pack("!I", 0))
            await writer.drain()

            response_bytes = await _read_clam_reply(reader)
            return _parse_clam_response(response_bytes.decode("utf-8", errors="replace"))
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _scan_via_clamscan(self, data: bytes) -> AVScanResult:
        binary = self._clamscan_path if self._clamscan_path is not None else shutil.which("clamscan")
        if not binary or not os.path.isfile(binary):
            return AVScanResult(
                status="error",
                error="ClamAV daemon is not configured and 'clamscan' binary is not installed.",
            )
        proc: asyncio.subprocess.Process | None = None
        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                "--no-summary",
                "--stdout",
                "-",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _stderr = await asyncio.wait_for(
                proc.communicate(input=data),
                timeout=self._timeout_seconds,
            )
        except TimeoutError:
            if proc is not None and proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                try:
                    await proc.wait()
                except OSError:
                    pass
            return AVScanResult(status="error", error="ClamAV 'clamscan' execution timed out.")
        except OSError:
            return AVScanResult(status="error", error="ClamAV 'clamscan' binary could not be executed.")

        if proc.returncode == 0:
            return AVScanResult(status="clean")
        if proc.returncode == 1:
            return _parse_clam_response(stdout.decode("utf-8", errors="replace"))
        return AVScanResult(
            status="error",
            error=f"ClamAV 'clamscan' exited with error code {proc.returncode}.",
        )


def _check_mime_signature(data: bytes, stripped_head: bytes, normalized_mime: str) -> str | None:
    """Return a rejection reason if data does not match declared MIME magic bytes."""
    if not normalized_mime:
        return None
    if normalized_mime == "application/pdf":
        if not stripped_head.startswith(b"%PDF-"):
            return "PDF header mismatch; file does not appear to be a valid PDF."
    elif normalized_mime == "image/png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "PNG signature mismatch; file does not appear to be a valid PNG."
    elif normalized_mime == "image/jpeg":
        if not data.startswith(b"\xff\xd8\xff"):
            return "JPEG signature mismatch; file does not appear to be a valid JPEG."
    elif normalized_mime == "image/gif":
        if not data.startswith((b"GIF87a", b"GIF89a")):
            return "GIF signature mismatch; file does not appear to be a valid GIF."
    elif normalized_mime == "image/webp":
        if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            return "WebP signature mismatch; file does not appear to be a valid WebP."
    elif normalized_mime == "audio/ogg":
        if not data.startswith(b"OggS"):
            return "Ogg signature mismatch; file does not appear to be a valid Ogg file."
    elif normalized_mime == "audio/mpeg":
        if not (data.startswith(b"ID3") or data[:2] in _MP3_FRAME_SYNCS):
            return "MPEG audio signature mismatch; file does not appear to be a valid MP3."
    elif normalized_mime in {"audio/wav", "audio/x-wav"}:
        if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
            return "WAV signature mismatch; file does not appear to be a valid WAV."
    elif normalized_mime in {"audio/webm", "video/webm"}:
        if not data.startswith(b"\x1a\x45\xdf\xa3"):
            return "WebM EBML signature mismatch; file does not appear to be a valid WebM."
    elif normalized_mime in {"audio/mp4", "video/mp4", "video/quicktime"}:
        if len(data) < 8 or b"ftyp" not in data[4:12]:
            return "MP4/MOV signature mismatch; missing ftyp box."
    elif normalized_mime.startswith("text/"):
        if b"\x00" in data:
            return "Binary NUL bytes are not permitted in text evidence."
    return None


def _run_static_checks(data: bytes, mime_type: str | None) -> ScanResult | None:
    """Return a failing ScanResult on static/magic violations, else None."""
    if not data:
        return ScanResult(
            clean=False,
            status="rejected",
            reason="Empty file payload.",
            scanner_engine="signature_only",
            antivirus_verified=False,
        )

    if _EICAR_SIG in data:
        return ScanResult(
            clean=False,
            status="infected",
            reason="Malware signature detected (EICAR test signature).",
            scanner_engine="signature_only",
            antivirus_verified=False,
        )

    stripped_head = _strip_bom_and_leading_ws(data)

    for magic, label in _EXECUTABLE_PREFIXES:
        if data.startswith(magic) or stripped_head.startswith(magic):
            return ScanResult(
                clean=False,
                status="rejected",
                reason=f"Executable or script content ({label}) is not permitted as evidence.",
                scanner_engine="signature_only",
                antivirus_verified=False,
            )

    lower_head = stripped_head.lower()
    for sig in _SCRIPT_HTML_PREFIXES:
        if lower_head.startswith(sig):
            return ScanResult(
                clean=False,
                status="rejected",
                reason="HTML, SVG, or script content is not permitted as evidence.",
                scanner_engine="signature_only",
                antivirus_verified=False,
            )

    mime_error = _check_mime_signature(data, stripped_head, _normalize_mime(mime_type))
    if mime_error is not None:
        return ScanResult(
            clean=False,
            status="rejected",
            reason=mime_error,
            scanner_engine="signature_only",
            antivirus_verified=False,
        )

    return None


class MalwareScanner:
    """Validates file magic bytes and delegates deep malware scanning to an AV engine.

    Fail-closed guarantee: signature-only checks NEVER return clean=True / status="clean".
    A real AntivirusEngine must execute successfully and report clean for clean=True.
    """

    def __init__(self, av_engine: AntivirusEngine | None = None) -> None:
        self._av_engine = av_engine

    @property
    def av_engine(self) -> AntivirusEngine | None:
        return self._av_engine

    async def check_av_readiness(self) -> dict[str, object]:
        """Return honest, non-secret antivirus readiness status."""
        if self._av_engine is None:
            return {
                "configured": False,
                "engine": "signature_only",
                "available": False,
                "detail": "No antivirus engine configured; uploads fail closed as unverified.",
            }
        engine_name = getattr(self._av_engine, "engine_name", "unknown_av")
        checker = getattr(self._av_engine, "check_readiness", None)
        if not callable(checker):
            return {
                "configured": True,
                "engine": engine_name,
                "available": False,
                "detail": "engine_readiness_not_supported",
            }
        try:
            available, detail = await checker()
        except Exception:
            return {
                "configured": True,
                "engine": engine_name,
                "available": False,
                "detail": "readiness_check_error",
            }
        return {
            "configured": True,
            "engine": engine_name,
            "available": bool(available),
            "detail": str(detail),
        }

    async def scan(self, data: bytes, mime_type: str | None = None) -> ScanResult:
        static_failure = _run_static_checks(data, mime_type)
        if static_failure is not None:
            return static_failure

        if self._av_engine is None:
            return ScanResult(
                clean=False,
                status="unverified",
                reason=(
                    "Static signature checks passed, but no antivirus engine executed "
                    "to verify this file."
                ),
                scanner_engine="signature_only",
                antivirus_verified=False,
            )

        engine_name = getattr(self._av_engine, "engine_name", "unknown_av")
        try:
            av_result = await self._av_engine.scan_bytes(data)
        except Exception:
            return ScanResult(
                clean=False,
                status="scanner_unavailable",
                reason=f"Antivirus engine '{engine_name}' failed during scanning.",
                scanner_engine=engine_name,
                antivirus_verified=False,
            )

        if av_result.status == "clean":
            return ScanResult(
                clean=True,
                status="clean",
                reason=None,
                scanner_engine=engine_name,
                antivirus_verified=True,
            )

        if av_result.status == "infected":
            detail = f" ({av_result.signature})" if av_result.signature else ""
            return ScanResult(
                clean=False,
                status="infected",
                reason=f"Antivirus engine '{engine_name}' detected malware{detail}.",
                scanner_engine=engine_name,
                antivirus_verified=False,
            )

        return ScanResult(
            clean=False,
            status="scanner_unavailable",
            reason=av_result.error or f"Antivirus engine '{engine_name}' is unavailable.",
            scanner_engine=engine_name,
            antivirus_verified=False,
        )
