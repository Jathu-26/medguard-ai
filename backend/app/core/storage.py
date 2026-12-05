"""Authenticated document encryption and malware scanning boundary."""
from __future__ import annotations

import base64
import os
import shlex
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

MAGIC = b"MG1"


def _key() -> bytes | None:
    encoded = get_settings().storage_encryption_key
    return base64.b64decode(encoded, validate=True) if encoded else None


def _parse_scan_command(command: str) -> list[str]:
    """Parse scanner CLI command safely across POSIX and Windows (preserving backslashes on Windows)."""
    tokens = shlex.split(command, posix=(os.name != "nt"))
    if os.name == "nt":
        # Strip surrounding double quotes that shlex(..., posix=False) retains on Windows
        tokens = [t[1:-1] if len(t) >= 2 and t[0] == '"' and t[-1] == '"' else t for t in tokens]
    return tokens


def seal(content: bytes) -> bytes:
    key = _key()
    if key is None:
        return content
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, content, None)


def open_bytes(content: bytes) -> bytes:
    if not content.startswith(MAGIC):
        if _key() is not None:
            raise RuntimeError("Unencrypted legacy document requires migration before access")
        return content
    key = _key()
    if key is None:
        raise RuntimeError("Document encryption key is unavailable")
    nonce = content[len(MAGIC):len(MAGIC) + 12]
    return AESGCM(key).decrypt(nonce, content[len(MAGIC) + 12:], None)


def scan(content: bytes, suffix: str) -> None:
    command = get_settings().malware_scan_command
    if not command:
        return
    tmp_dir = get_settings().processing_tmp_dir or None
    with tempfile.NamedTemporaryFile(dir=tmp_dir, suffix=suffix, delete=False) as handle:
        path = Path(handle.name)
        handle.write(content)
    try:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        result = subprocess.run([*_parse_scan_command(command), str(path)], capture_output=True, timeout=30, check=False)
        if result.returncode != 0:
            raise ValueError("Malware scan failed or detected unsafe content")
    finally:
        path.unlink(missing_ok=True)


@contextmanager
def readable_path(path: Path, original_name: str):
    if path.suffix.lower() != ".enc":
        if _key() is not None:
            raise RuntimeError("Unencrypted legacy document requires migration before processing")
        yield path
        return
    content = open_bytes(path.read_bytes())
    tmp_dir = get_settings().processing_tmp_dir or None
    with tempfile.NamedTemporaryFile(dir=tmp_dir, suffix=Path(original_name).suffix.lower(), delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        yield temporary
    finally:
        temporary.unlink(missing_ok=True)
