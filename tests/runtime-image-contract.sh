#!/bin/bash
# CI or an approved build host only: pulls image layers, never uses a live profile.
set -euo pipefail
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IMAGE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hermes"]["image"])' "$ROOT/plugins/lock.json")
docker pull "$IMAGE"
docker run --rm --network none --user 1000:1000 \
  --tmpfs /tmp:rw,exec,mode=1777 \
  --tmpfs /opt/data:rw,exec,uid=1000,gid=1000,mode=0700 \
  --mount "type=bind,source=$ROOT,target=/chart,readonly" \
  --mount "type=bind,source=$ROOT/files/paseo-host,target=/opt/hermes-paseo-dashboard-control,readonly" \
  --mount "type=bind,source=$ROOT/files/paseo-host/hermes,target=/opt/hermes/libexec/hermes,readonly" \
  --env HOME=/opt/data --env HERMES_HOME=/opt/data --env PYTHONDONTWRITEBYTECODE=1 \
  --entrypoint /opt/hermes/.venv/bin/python \
  "$IMAGE" -P /chart/tests/runtime-image-contract.py
# Keep the functional checks above and also exercise the image's actual PID 1,
# stage2 hooks, profile reconciler and service supervision using rendered values.
python3 "$ROOT/tests/runtime-boot-contract.py"
