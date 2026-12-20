#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DIGEST=sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b

grep -q '^version: 2.2.0$' "$ROOT/Chart.yaml"
grep -q '^appVersion: "0.23.6"$' "$ROOT/Chart.yaml"
grep -q "v0.23.6@$DIGEST" "$ROOT/values.yaml"
grep -q "v0.23.6@$DIGEST" "$ROOT/docker/Dockerfile.hermes-agent"
grep -q "v0.23.6@$DIGEST" "$ROOT/docker/build-image.sh"
if grep -nE 'nousresearch/hermes-agent:(latest|0\.17\.4)' \
  "$ROOT/values.yaml" "$ROOT/docker/Dockerfile.hermes-agent" "$ROOT/docker/build-image.sh"; then
  echo "floating or incompatible Hermes runtime reference found" >&2
  exit 1
fi
python3 - "$ROOT" <<'PY'
import json
from pathlib import Path
import sys
import yaml

root = Path(sys.argv[1])
chart = yaml.safe_load((root / 'Chart.yaml').read_text())
values = yaml.safe_load((root / 'values.yaml').read_text())
lock = json.loads((root / 'plugins/lock.json').read_text())
image = values['hermes']['image']
assert lock['hermes']['version'] == chart['appVersion'] == '0.23.6'
assert lock['hermes']['image'] == image['repository'] + ':' + image['tag']
assert lock['hermes']['commit'] == 'a6d60eda2aa6d0bf59189a79647ca8e35600a141'
assert image['pullPolicy'] == 'IfNotPresent'
PY
echo "runtime release contract: PASS"
