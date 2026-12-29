"""Exercise the isolated S3 and ClamAV services used by the browser fixture."""

from io import BytesIO
from uuid import uuid4

from botocore.exceptions import ClientError

from orchestrasecai.config import get_settings
from orchestrasecai.domain.evidence.parser import RejectedDocument
from orchestrasecai.domain.evidence.storage import StorageUnavailable, artifact_store, malware_scan


def main() -> None:
    store = artifact_store()
    block = store.client.get_public_access_block(Bucket=store.bucket)[
        "PublicAccessBlockConfiguration"
    ]
    assert all(block.values()), "The synthetic bucket must block public access"

    key = f"qualification/{uuid4()}/payload"
    content = b"synthetic private artifact"
    store.put(key, BytesIO(content), len(content))
    try:
        assert store.read(key, len(content)) == content
        try:
            store.put(key, BytesIO(content), len(content))
        except ClientError as error:
            assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 412
        else:
            raise AssertionError("Object overwrite must be refused")
    finally:
        store.delete(key)
    try:
        store.read(key, len(content))
    except ClientError as error:
        assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 404
    else:
        raise AssertionError("Deleted object was still readable")

    malware_scan(content)
    eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    try:
        malware_scan(eicar)
    except RejectedDocument:
        pass
    else:
        raise AssertionError("EICAR test pattern was accepted")

    settings = get_settings()
    socket_path = settings.grc_artifact_clamd_socket
    try:
        settings.grc_artifact_clamd_socket = "/tmp/osc-missing-clamd.sock"
        try:
            malware_scan(content)
        except (StorageUnavailable, OSError):
            pass
        else:
            raise AssertionError("Unavailable scanner did not fail closed")
    finally:
        settings.grc_artifact_clamd_socket = socket_path
    malware_scan(content)
    print("Private object and ClamAV qualification checks passed")


if __name__ == "__main__":
    main()
