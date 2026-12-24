"""Standalone private evidence filesystem storage with quarantine, atomic commits, and range streaming.

Adapted from ``origin/dynamic-dashboard/feature/b10a-backend-consolidation``
(commit ``7d2e75e``, ``backend/app/services/evidence_storage.py``) with additional
hardening: ``O_NOFOLLOW`` symlink defense, ``O_EXCL`` owner-only quarantine writes,
non-overwriting atomic promotion via ``os.link`` + ``unlink``, constant-time SHA-256
verification, strict ASCII byte-range parsing, and configurable root via existing
``Settings.evidence_storage_dir``.

Not wired into live API endpoints in Batch 1A.
"""

from __future__ import annotations

import errno
import hashlib
import hmac
import os
import re
import stat
import time
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from app.config import Settings

_OPAQUE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
_ASCII_DIGITS_RE = re.compile(r"^[0-9]+$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_FORBIDDEN_ROOT_PARTS = frozenset({"frontend", "public", "dist", "static", "cipher-frontend-portal"})
_READ_CHUNK_BYTES = 65536
_DEFAULT_MAX_RANGE_CHUNK_BYTES = 2 * 1024 * 1024
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)


class StorageSecurityError(PermissionError):
    """Raised when a storage path escapes the private root, uses symlinks, or fails integrity."""


class EvidenceSizeLimitError(ValueError):
    """Raised when a streamed upload exceeds the configured byte limit."""


class EmptyUploadError(ValueError):
    """Raised when a streamed upload contains zero bytes."""


class MissingStorageObjectError(FileNotFoundError):
    """Raised when an expected evidence object is absent from private storage."""


class InvalidByteRangeError(ValueError):
    """Raised when an HTTP Range header is malformed or outside object bounds."""


@dataclass(frozen=True, slots=True)
class QuarantineStreamResult:
    """Integrity metadata produced strictly via chunked streaming write."""

    opaque_quarantine_id: str
    size_bytes: int
    sha256_checksum: str


@dataclass(frozen=True, slots=True)
class ByteRangeSpec:
    """Resolved inclusive HTTP Range bounds for partial media streaming (206)."""

    start: int
    end: int
    total_size: int

    @property
    def content_length(self) -> int:
        return self.end - self.start + 1

    @property
    def content_range_header(self) -> str:
        return f"bytes {self.start}-{self.end}/{self.total_size}"


def resolve_http_byte_range(
    range_header: str | None,
    *,
    total_size: int,
    max_chunk_bytes: int = _DEFAULT_MAX_RANGE_CHUNK_BYTES,
) -> ByteRangeSpec | None:
    """Parse a single explicit HTTP byte range (``bytes=start-end``) strictly."""
    if total_size <= 0:
        raise MissingStorageObjectError("Cannot stream empty or missing storage object.")
    if max_chunk_bytes <= 0:
        raise ValueError("max_chunk_bytes must be a positive integer.")
    if range_header is None or not range_header.strip():
        return None

    raw = range_header.strip()
    if "," in raw or not raw.lower().startswith("bytes="):
        raise InvalidByteRangeError("Only single explicit 'bytes=' ranges are supported.")
    spec = raw[6:].strip()
    if "-" not in spec:
        raise InvalidByteRangeError("Malformed byte range specification.")

    start_str, end_str = spec.split("-", 1)
    start_str = start_str.strip()
    end_str = end_str.strip()
    if not start_str and not end_str:
        raise InvalidByteRangeError("Empty byte range bounds.")

    if not start_str:
        # Suffix byte range: bytes=-N
        if not _ASCII_DIGITS_RE.fullmatch(end_str):
            raise InvalidByteRangeError("Invalid suffix byte length.")
        suffix_len = int(end_str)
        if suffix_len <= 0:
            raise InvalidByteRangeError("Suffix byte length must be positive.")
        start = max(0, total_size - suffix_len)
        end = total_size - 1
        return ByteRangeSpec(start=start, end=end, total_size=total_size)

    if not _ASCII_DIGITS_RE.fullmatch(start_str):
        raise InvalidByteRangeError("Invalid range start byte offset.")
    start = int(start_str)
    if start < 0 or start >= total_size:
        raise InvalidByteRangeError("Requested range start exceeds object size.")

    if end_str:
        if not _ASCII_DIGITS_RE.fullmatch(end_str):
            raise InvalidByteRangeError("Invalid range end byte offset.")
        end = int(end_str)
        if end < start:
            raise InvalidByteRangeError("Range end offset cannot precede start offset.")
        end = min(end, total_size - 1)
    else:
        end = min(start + max_chunk_bytes - 1, total_size - 1)

    return ByteRangeSpec(start=start, end=end, total_size=total_size)


@runtime_checkable
class EvidenceStorageProvider(Protocol):
    """Replaceable private evidence binary backend (local private FS -> object store later)."""

    provider_id: str

    def put_quarantine_stream(
        self,
        chunks: Iterable[bytes],
        *,
        max_bytes: int,
    ) -> QuarantineStreamResult: ...

    def promote_to_immutable(
        self,
        *,
        opaque_quarantine_id: str,
        target_storage_key: str,
        expected_sha256: str,
    ) -> str: ...

    def discard_quarantine(self, opaque_quarantine_id: str) -> None: ...

    def object_exists(self, storage_key: str) -> bool: ...

    def verify_object_checksum(self, storage_key: str, expected_sha256: str) -> bool: ...

    def open_range_stream(
        self,
        storage_key: str,
        *,
        byte_range: ByteRangeSpec | None = None,
        chunk_size: int = _READ_CHUNK_BYTES,
    ) -> Iterator[bytes]: ...


def _validate_opaque_identifier(identifier: str) -> str:
    if (
        not isinstance(identifier, str)
        or not identifier
        or ".." in identifier
        or "/" in identifier
        or "\\" in identifier
        or "\x00" in identifier
        or not _OPAQUE_SEGMENT_RE.fullmatch(identifier)
    ):
        raise StorageSecurityError(
            "Opaque storage identifier failed traversal and character validation."
        )
    return identifier


def _validate_sha256_hex(expected_sha256: str) -> str:
    if not isinstance(expected_sha256, str) or not _SHA256_HEX_RE.fullmatch(expected_sha256):
        raise StorageSecurityError("Expected SHA-256 digest must be a 64-character hex string.")
    return expected_sha256.lower()


def _ensure_private_storage_root(root_dir: str | Path) -> Path:
    raw_root = Path(root_dir)
    if not str(root_dir).strip():
        raise StorageSecurityError("Private evidence storage root cannot be empty.")
    if raw_root.is_symlink():
        raise StorageSecurityError("Private evidence storage root cannot be a symlink.")
    if raw_root.exists() and not raw_root.is_dir():
        raise StorageSecurityError("Private evidence storage root must be a directory.")

    resolved = raw_root.resolve()
    parts = [part.lower() for part in resolved.parts]
    for forbidden_parent in _FORBIDDEN_ROOT_PARTS:
        if forbidden_parent in parts:
            raise StorageSecurityError(
                f"Private evidence storage cannot reside inside '{forbidden_parent}'."
            )
    return resolved


def _open_regular_readonly(path: Path, missing_message: str) -> int:
    """Open an existing regular file strictly without following symlinks."""
    try:
        fd = os.open(path, os.O_RDONLY | _O_NOFOLLOW | _O_CLOEXEC)
    except FileNotFoundError as exc:
        raise MissingStorageObjectError(missing_message) from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise StorageSecurityError("Symlinks are prohibited inside private evidence storage.") from exc
        raise

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise StorageSecurityError("Target evidence entry is not a regular file.")
    except Exception:
        os.close(fd)
        raise
    return fd


def _fsync_dir(dir_path: Path) -> None:
    """Best-effort directory fsync for POSIX durability of atomic rename/link operations."""
    if not hasattr(os, "O_DIRECTORY"):
        return
    try:
        dir_fd = os.open(dir_path, os.O_RDONLY | os.O_DIRECTORY | _O_CLOEXEC)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)


class LocalPrivateEvidenceStorageProvider:
    """Private filesystem storage separating quarantined uploads from immutable objects."""

    provider_id = "LOCAL_PRIVATE_FS"

    def __init__(self, root_dir: str | Path) -> None:
        self._root = _ensure_private_storage_root(root_dir)
        self._root.mkdir(parents=True, exist_ok=True)
        os.chmod(self._root, 0o700)

        quarantine_raw = self._root / "quarantine"
        objects_raw = self._root / "objects"
        if quarantine_raw.is_symlink() or objects_raw.is_symlink():
            raise StorageSecurityError(
                "Quarantine and immutable object directories must not be symlinks."
            )
        quarantine_raw.mkdir(parents=True, exist_ok=True)
        objects_raw.mkdir(parents=True, exist_ok=True)
        os.chmod(quarantine_raw, 0o700)
        os.chmod(objects_raw, 0o700)

        self._quarantine_dir = quarantine_raw.resolve()
        self._objects_dir = objects_raw.resolve()

    @property
    def root_dir(self) -> Path:
        return self._root

    def _quarantine_path(self, opaque_id: str) -> Path:
        safe_id = _validate_opaque_identifier(opaque_id)
        raw_candidate = self._quarantine_dir / f"{safe_id}.part"
        if raw_candidate.is_symlink():
            raise StorageSecurityError("Symlinks are prohibited inside quarantine storage.")
        candidate = raw_candidate.resolve()
        if candidate.parent != self._quarantine_dir:
            raise StorageSecurityError("Quarantine path escaped quarantine root.")
        return candidate

    def _object_path(self, storage_key: str) -> Path:
        safe_key = _validate_opaque_identifier(storage_key)
        raw_candidate = self._objects_dir / safe_key
        if raw_candidate.is_symlink():
            raise StorageSecurityError("Symlinks are prohibited inside immutable storage.")
        candidate = raw_candidate.resolve()
        if candidate.parent != self._objects_dir:
            raise StorageSecurityError("Storage object path escaped objects root.")
        return candidate

    def get_quarantine_file_path(self, opaque_quarantine_id: str) -> Path:
        """Internal validated filesystem handle for quarantine scanning/validation."""
        path = self._quarantine_path(opaque_quarantine_id)
        if not path.is_file():
            raise MissingStorageObjectError(
                f"Quarantined upload '{opaque_quarantine_id}' is missing."
            )
        return path

    def get_object_file_path(self, storage_key: str) -> Path:
        """Internal validated filesystem handle for OCR or integrity verification only."""
        path = self._object_path(storage_key)
        if not path.is_file():
            raise MissingStorageObjectError(f"Evidence object '{storage_key}' is missing.")
        return path

    def quarantine_exists(self, opaque_quarantine_id: str) -> bool:
        try:
            path = self._quarantine_path(opaque_quarantine_id)
            st = os.lstat(path)
            return stat.S_ISREG(st.st_mode)
        except (StorageSecurityError, FileNotFoundError):
            return False

    def compensate_rollback_promoted_object(self, storage_key: str) -> None:
        """Compensating cleanup invoked solely when DB commit fails right after promotion."""
        obj = self._object_path(storage_key)
        try:
            st = os.lstat(obj)
        except FileNotFoundError:
            return
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            raise StorageSecurityError("Refusing rollback cleanup on non-regular object.")
        os.chmod(obj, 0o600)
        obj.unlink(missing_ok=True)
        _fsync_dir(self._objects_dir)

    def cleanup_orphan_quarantine_files(
        self,
        *,
        referenced_quarantine_ids: set[str],
        min_age_seconds: int = 3600,
    ) -> int:
        """Remove unreferenced stale quarantine .part files left by interrupted uploads."""
        removed = 0
        cutoff = time.time() - max(0, min_age_seconds)
        for entry in self._quarantine_dir.iterdir():
            if entry.is_symlink() or not entry.is_file() or entry.suffix != ".part":
                continue
            q_id = entry.stem
            if q_id in referenced_quarantine_ids:
                continue
            try:
                st = os.lstat(entry)
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
                continue
            if min_age_seconds == 0 or st.st_mtime <= cutoff:
                entry.unlink(missing_ok=True)
                removed += 1
        return removed

    def put_quarantine_stream(
        self,
        chunks: Iterable[bytes],
        *,
        max_bytes: int,
    ) -> QuarantineStreamResult:
        """Stream chunks strictly to quarantine with O_EXCL, 0o600 perms, and cleanup on error."""
        if max_bytes <= 0:
            raise ValueError("max_bytes must be a positive integer.")

        opaque_id = f"q_{uuid.uuid4().hex}"
        temp_path = self._quarantine_path(opaque_id)
        digest = hashlib.sha256()
        total = 0
        created = False

        try:
            fd = os.open(
                temp_path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | _O_NOFOLLOW | _O_CLOEXEC,
                0o600,
            )
            created = True
            with os.fdopen(fd, "wb") as handle:
                for chunk in chunks:
                    if not chunk:
                        continue
                    data = bytes(chunk) if not isinstance(chunk, bytes) else chunk
                    total += len(data)
                    if total > max_bytes:
                        raise EvidenceSizeLimitError(
                            f"Uploaded file exceeded configured maximum of {max_bytes} bytes."
                        )
                    digest.update(data)
                    handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())

            if total == 0:
                raise EmptyUploadError("Uploaded evidence stream contained zero bytes.")

            os.chmod(temp_path, 0o600)
            _fsync_dir(self._quarantine_dir)
            return QuarantineStreamResult(
                opaque_quarantine_id=opaque_id,
                size_bytes=total,
                sha256_checksum=digest.hexdigest(),
            )
        except BaseException:
            if created:
                temp_path.unlink(missing_ok=True)
            raise

    def promote_to_immutable(
        self,
        *,
        opaque_quarantine_id: str,
        target_storage_key: str,
        expected_sha256: str,
    ) -> str:
        """Atomically promote a verified quarantine artifact without overwriting existing objects."""
        expected_digest = _validate_sha256_hex(expected_sha256)
        src = self._quarantine_path(opaque_quarantine_id)
        dst = self._object_path(target_storage_key)

        # Re-hash quarantined file via O_NOFOLLOW descriptor before promotion.
        fd = _open_regular_readonly(
            src,
            f"Quarantined upload '{opaque_quarantine_id}' is missing.",
        )
        digest = hashlib.sha256()
        with os.fdopen(fd, "rb") as handle:
            while buf := handle.read(_READ_CHUNK_BYTES):
                digest.update(buf)
        if not hmac.compare_digest(digest.hexdigest(), expected_digest):
            raise StorageSecurityError(
                "Quarantined evidence checksum mismatch detected before promotion."
            )

        # Atomic non-overwriting commit on same filesystem: hard-link dst, then unlink src.
        try:
            os.link(src, dst)
        except FileExistsError as exc:
            raise FileExistsError(
                f"Target storage key '{target_storage_key}' already exists (no overwrite)."
            ) from exc
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                raise FileExistsError(
                    f"Target storage key '{target_storage_key}' already exists (no overwrite)."
                ) from exc
            raise

        try:
            os.chmod(dst, 0o440)
            src.unlink()
        except Exception:
            # Avoid leaving an orphaned duplicate on unexpected post-link failure.
            if dst.exists() and not dst.is_symlink():
                try:
                    os.chmod(dst, 0o600)
                except OSError:
                    pass
                dst.unlink(missing_ok=True)
            raise

        _fsync_dir(self._objects_dir)
        _fsync_dir(self._quarantine_dir)
        return target_storage_key

    def discard_quarantine(self, opaque_quarantine_id: str) -> None:
        """Delete failed, infected, or aborted quarantine artifacts."""
        self._quarantine_path(opaque_quarantine_id).unlink(missing_ok=True)

    def object_exists(self, storage_key: str) -> bool:
        try:
            obj = self._object_path(storage_key)
            st = os.lstat(obj)
            return stat.S_ISREG(st.st_mode)
        except (StorageSecurityError, FileNotFoundError):
            return False

    def get_object_size(self, storage_key: str) -> int:
        obj = self._object_path(storage_key)
        try:
            st = os.lstat(obj)
        except FileNotFoundError as exc:
            raise MissingStorageObjectError(f"Evidence object '{storage_key}' is missing.") from exc
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            raise StorageSecurityError("Evidence entry is not a regular file.")
        return st.st_size

    def verify_object_checksum(self, storage_key: str, expected_sha256: str) -> bool:
        expected_digest = _validate_sha256_hex(expected_sha256)
        obj = self._object_path(storage_key)
        fd = _open_regular_readonly(obj, f"Evidence object '{storage_key}' is missing.")
        digest = hashlib.sha256()
        with os.fdopen(fd, "rb") as handle:
            while buf := handle.read(_READ_CHUNK_BYTES):
                digest.update(buf)
        return hmac.compare_digest(digest.hexdigest(), expected_digest)

    def open_range_stream(
        self,
        storage_key: str,
        *,
        byte_range: ByteRangeSpec | None = None,
        chunk_size: int = _READ_CHUNK_BYTES,
    ) -> Iterator[bytes]:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer.")

        obj = self._object_path(storage_key)
        fd = _open_regular_readonly(
            obj,
            f"Evidence object '{storage_key}' could not be located in storage.",
        )
        try:
            total_size = os.fstat(fd).st_size
            if total_size <= 0:
                raise MissingStorageObjectError("Cannot stream empty or missing storage object.")
            if byte_range is not None:
                if (
                    byte_range.start < 0
                    or byte_range.end < byte_range.start
                    or byte_range.end >= total_size
                ):
                    raise InvalidByteRangeError("Requested byte range exceeds object bounds.")
                start = byte_range.start
                end = byte_range.end
            else:
                start = 0
                end = total_size - 1
            remaining = end - start + 1
        except Exception:
            os.close(fd)
            raise

        def _stream() -> Iterator[bytes]:
            with os.fdopen(fd, "rb") as handle:
                handle.seek(start)
                left = remaining
                while left > 0:
                    data = handle.read(min(chunk_size, left))
                    if not data:
                        break
                    left -= len(data)
                    yield data

        return _stream()


def create_private_evidence_storage_from_settings(
    settings: Settings | None = None,
) -> LocalPrivateEvidenceStorageProvider:
    """Build a provider using existing CIPHER ``Settings.evidence_storage_dir`` config."""
    if settings is None:
        from app.config import get_settings

        settings = get_settings()
    return LocalPrivateEvidenceStorageProvider(settings.evidence_storage_dir)
