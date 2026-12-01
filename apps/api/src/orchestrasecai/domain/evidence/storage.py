"""Deployment-managed object storage, malware scanning, and isolated extraction."""

import json
import os
import socket
import struct
import subprocess
import sys
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

import boto3
from botocore.config import Config

from orchestrasecai.config import get_settings
from orchestrasecai.domain.evidence.parser import RejectedDocument


class StorageUnavailable(RuntimeError):
    pass


class ObjectStore:
    def __init__(self, bucket: str, client) -> None:
        self.bucket = bucket
        self.client = client

    def put(self, key: str, file: BinaryIO, length: int) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=file,
            ContentLength=length,
            ContentType="application/octet-stream",
            IfNoneMatch="*",
        )

    def read(self, key: str, expected_size: int) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        with closing(response["Body"]) as body:
            if response["ContentLength"] != expected_size:
                raise RejectedDocument("Stored artifact length mismatch")
            data = body.read(expected_size + 1)
        if len(data) != expected_size:
            raise RejectedDocument("Stored artifact length mismatch")
        return data

    def delete(self, key: str) -> None:
        """S3 deletion is idempotent, including when the object was never written."""
        self.client.delete_object(Bucket=self.bucket, Key=key)


@lru_cache
def artifact_store() -> ObjectStore:
    settings = get_settings()
    if not settings.grc_artifact_bucket:
        raise StorageUnavailable("Artifact storage is unavailable")
    client = boto3.client(
        "s3",
        endpoint_url=settings.grc_artifact_s3_endpoint or None,
        region_name=settings.grc_artifact_s3_region,
        config=Config(
            connect_timeout=5,
            read_timeout=20,
            retries={"max_attempts": 1, "mode": "standard"},
            s3={"addressing_style": "path"},
        ),
    )
    return ObjectStore(settings.grc_artifact_bucket, client)


def malware_scan(data: bytes) -> None:
    """Use deployment-owned Unix socket credentials and fail closed."""
    endpoint = get_settings().grc_artifact_clamd_socket
    if not endpoint:
        raise StorageUnavailable("Evidence malware scanning unavailable")
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(20)
        connection.connect(endpoint)
        connection.sendall(b"zINSTREAM\0")
        for offset in range(0, len(data), 65_536):
            chunk = data[offset : offset + 65_536]
            connection.sendall(struct.pack("!I", len(chunk)))
            connection.sendall(chunk)
        connection.sendall(b"\0\0\0\0")
        answer = bytearray()
        while b"\0" not in answer and len(answer) <= 4_096:
            block = connection.recv(1024)
            if not block:
                break
            answer.extend(block)
    result = bytes(answer).rstrip(b"\0\r\n")
    if result.endswith(b" FOUND"):
        raise RejectedDocument("Artifact rejected by malware scanner")
    if result != b"stream: OK":
        raise StorageUnavailable("Evidence malware scanning unavailable")


def parse_document(data: bytes, kind: str) -> list[dict]:
    settings = get_settings()
    with NamedTemporaryFile(prefix="osc-evidence-") as temporary:
        temporary.write(data)
        temporary.flush()
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orchestrasecai.domain.evidence.parse_process",
                    str(Path(temporary.name)),
                    kind,
                ],
                env={
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PATH": os.defpath,
                    "GRC_OCR_ENABLED": "1" if settings.grc_artifact_ocr_enabled else "0",
                    "GRC_OCR_LANGUAGE": settings.grc_artifact_ocr_language,
                },
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=55 if settings.grc_artifact_ocr_enabled and kind == ".pdf" else 14,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RejectedDocument("Document exceeded parser resource limits") from exc
    if completed.returncode == 3:
        raise StorageUnavailable("Configured local OCR is unavailable")
    if completed.returncode != 0 or len(completed.stdout) > 9_000_000:
        raise RejectedDocument("Malformed, active, or unsupported document")
    return json.loads(completed.stdout)
