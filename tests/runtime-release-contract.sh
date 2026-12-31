#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DIGEST=sha256:9f8dd7b15c93167a77a9fc0b72eca822d1ff35c322f5cdd0381c3bb18ca3d312

grep -q '^version: 2.3.0$' "$ROOT/Chart.yaml"
grep -q '^appVersion: "1.1.2"$' "$ROOT/Chart.yaml"
# The chart runs the Woow build of this base (docker/Dockerfile.hermes-agent).
grep -q "v1.1.2@$DIGEST" "$ROOT/docker/Dockerfile.hermes-agent"
grep -q "v1.1.2@$DIGEST" "$ROOT/docker/build-image.sh"
if grep -nE 'nousresearch/hermes-agent:(latest|0\.17\.4)' \
  "$ROOT/values.yaml" "$ROOT/docker/Dockerfile.hermes-agent" "$ROOT/docker/build-image.sh"; then
  echo "floating or incompatible Hermes runtime reference found" >&2
  exit 1
fi
python3 - "$ROOT" <<'PY'
import json
from pathlib import Path
import re
import sys
import yaml

root = Path(sys.argv[1])
chart = yaml.safe_load((root / 'Chart.yaml').read_text())
values = yaml.safe_load((root / 'values.yaml').read_text())
lock = json.loads((root / 'plugins/lock.json').read_text())
image = values['hermes']['image']
assert lock['hermes']['version'] == chart['appVersion'] == '1.1.2'
assert lock['hermes']['image'] == image['repository'] + ':' + image['tag']
assert image['repository'] == 'ghcr.io/woowtech/woow-k3s-hermes-agent', image
tag, _, digest = image['tag'].partition('@')
# The release pin: the tag image.yml promotes, on the tested digest.
assert tag == '1.1.2-woow1', image
workflow = (root / '.github/workflows/image.yml').read_text()
assert '\n  VERSION: 1.1.2-woow1\n' in workflow
assert re.search(r'-t "\$IMAGE:latest|:latest\b', workflow) is None, 'image.yml must never push latest'
pending = lock['hermes'].get('notes', '').startswith('PENDING IMAGE DIGEST')
if digest:
    assert digest.startswith('sha256:') and len(digest) == 71, image
    assert not pending, 'drop the PENDING IMAGE DIGEST sentence once the digest is pinned'
else:
    # Chart 2.3.0 draft: the candidate is not built yet. Only allowed with the PENDING sentence.
    assert pending, 'an image tag without a digest needs the PENDING IMAGE DIGEST sentence in plugins/lock.json'
    print('::warning::chart 2.3.0: hermes.image has no digest yet (PENDING IMAGE DIGEST); keep this chart a draft')
assert lock['hermes']['base_image'] == ('docker.io/nousresearch/hermes-agent:v1.1.2@'
                                        'sha256:9f8dd7b15c93167a77a9fc0b72eca822d1ff35c322f5cdd0381c3bb18ca3d312')
assert lock['hermes']['commit'] == 'd8778557d325ba4ad5c7da02ec9717c7e7b72e66'

# 1.1.2 contains the hermes-agent 1.0.1 Dashboard fix: the 0.23.6 backport must not come back.
docker = root / 'docker'
dockerfile = (docker / 'Dockerfile.hermes-agent').read_text()
assert 'apply-upstream-fixes.sh' not in dockerfile
assert not (docker / 'patches/apply-upstream-fixes.sh').exists()
assert not (docker / 'patches/hermes-0.23.6-upstream-1.0.1-dashboard.diff').exists()
assert image['pullPolicy'] == 'IfNotPresent'
PY
echo "runtime release contract: PASS"
