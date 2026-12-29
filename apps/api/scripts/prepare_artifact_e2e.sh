#!/usr/bin/env bash
set -euo pipefail
unset AWS_PROFILE AWS_DEFAULT_PROFILE

# Local synthetic evidence services. Run from any directory with Docker available.
socket_dir=${OSC_ARTIFACT_SOCKET_DIR:-/tmp/osc-artifact-clam}
mkdir -p "$socket_dir"
chmod 0777 "$socket_dir"

if ! docker container inspect osc-artifact-clam >/dev/null 2>&1; then
  docker run -d --name osc-artifact-clam \
    --mount "type=bind,src=$socket_dir,dst=/tmp" \
    -e CLAMAV_NO_FRESHCLAMD=true clamav/clamav:1.4 >/dev/null
else
  docker start osc-artifact-clam >/dev/null
fi

if ! docker container inspect osc-artifact-s3 >/dev/null 2>&1; then
  docker run -d --name osc-artifact-s3 \
    -p 127.0.0.1:59003:4566 \
    -e SERVICES=s3 localstack/localstack:4.10 >/dev/null
else
  docker start osc-artifact-s3 >/dev/null
fi

for attempt in $(seq 1 90); do
  if [ -S "$socket_dir/clamd.sock" ] && \
      curl -fsS http://127.0.0.1:59003/_localstack/health | python -c 'import json,sys; assert json.load(sys.stdin)["services"]["s3"] in ("available", "running")' 2>/dev/null; then
    break
  fi
  if [ "$attempt" -eq 90 ]; then
    echo 'Artifact services did not become ready' >&2
    exit 1
  fi
  sleep 2
done

python - <<'PY'
import boto3
from botocore.exceptions import ClientError

client = boto3.client(
    "s3", endpoint_url="http://127.0.0.1:59003", region_name="us-east-1",
    aws_access_key_id="test", aws_secret_access_key="test",
)
try:
    client.create_bucket(Bucket="osc-synthetic-evidence")
except ClientError as error:
    if error.response["Error"]["Code"] not in {"BucketAlreadyExists", "BucketAlreadyOwnedByYou"}:
        raise
client.put_public_access_block(
    Bucket="osc-synthetic-evidence",
    PublicAccessBlockConfiguration={
        "BlockPublicAcls": True, "IgnorePublicAcls": True,
        "BlockPublicPolicy": True, "RestrictPublicBuckets": True,
    },
)
print("Synthetic evidence bucket is ready")
PY
