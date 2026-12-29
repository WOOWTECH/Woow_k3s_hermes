#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DIGEST=sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b

grep -q '^version: 2.2.4$' "$ROOT/Chart.yaml"
grep -q '^appVersion: "0.23.6"$' "$ROOT/Chart.yaml"
# The chart runs the Woow build of this base (docker/Dockerfile.hermes-agent).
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
assert image['repository'] == 'ghcr.io/woowtech/woow-k3s-hermes-agent', image
tag, _, digest = image['tag'].partition('@')
assert tag.startswith('0.23.6-woow2') and digest.startswith('sha256:') and len(digest) == 71, image
# The release pin: the tag image.yml promotes, on the tested digest.
assert tag == '0.23.6-woow2', image
assert digest == 'sha256:874abdd738ee659efc0d11dffe64c574832abcaac04f3eb0b12387e708ef98f1', image
workflow = (root / '.github/workflows/image.yml').read_text()
assert '\n  VERSION: 0.23.6-woow2\n' in workflow
assert __import__('re').search(r'-t "\$IMAGE:latest|:latest\b', workflow) is None, 'image.yml must never push latest'
assert lock['hermes']['base_image'] == ('docker.io/nousresearch/hermes-agent:v0.23.6@'
                                        'sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b')

# The upstream fix must be applied by a fatal, pinned step, never by a
# best-effort one.
import hashlib, re
docker = root / 'docker'
dockerfile = (docker / 'Dockerfile.hermes-agent').read_text()
apply_lines = [l for l in dockerfile.splitlines() if 'apply-upstream-fixes.sh' in l]
assert apply_lines == ['RUN sh /tmp/woow-patches/apply-upstream-fixes.sh && rm -rf /tmp/woow-patches'], apply_lines
assert dockerfile.rstrip().splitlines()[-1].startswith('#'), 'nothing may follow the fix layer but labels/comments'
tail = dockerfile[dockerfile.index('apply-upstream-fixes.sh'):]
assert not re.search(r'^(RUN|COPY|ADD)\b', tail.split('\n', 1)[1], re.M), 'no build step may follow the fix layer'
script = (docker / 'patches/apply-upstream-fixes.sh').read_text()
assert 'set -eu' in script and '|| true' not in script
diff = docker / 'patches/hermes-0.23.6-upstream-1.0.1-dashboard.diff'
pin = re.search(r'^DIFF_SHA256=([0-9a-f]{64})$', script, re.M).group(1)
assert hashlib.sha256(diff.read_bytes()).hexdigest() == pin
pre = (docker / 'patches/upstream-fixes.pre.sha256').read_text().split()
post = (docker / 'patches/upstream-fixes.post.sha256').read_text().split()
assert pre[1::2] == post[1::2] == ['hermes_cli/web_git.py', 'hermes_cli/dashboard_auth/middleware.py']
assert all(len(h) == 64 for h in pre[0::2] + post[0::2]) and set(pre[0::2]).isdisjoint(post[0::2])
assert lock['hermes']['commit'] == 'a6d60eda2aa6d0bf59189a79647ca8e35600a141'
assert image['pullPolicy'] == 'IfNotPresent'
PY
echo "runtime release contract: PASS"
