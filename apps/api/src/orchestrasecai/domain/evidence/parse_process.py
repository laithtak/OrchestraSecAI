"""Evidence extraction subprocess with hard resource limits on Linux."""

import json
import resource
import sys
from pathlib import Path

from orchestrasecai.domain.evidence.parser import extract


def main() -> int:
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    try:
        chunks = extract(Path(sys.argv[1]), sys.argv[2])
        json.dump(chunks, sys.stdout, ensure_ascii=True)
    except Exception:  # noqa: BLE001 - parser internals must not escape to the caller
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
