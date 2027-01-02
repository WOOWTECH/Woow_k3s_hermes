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

# PyAV 19.1.0 (FFmpeg 9.1) instead of the base's 18.1.1 (FFmpeg 8.1.3, 15 Critical/High CVEs): pinned
# by hash for both architectures, installed without resolution or cache, the uv-cache copy dropped,
# faster-whisper patched (the HA add-on's file, byte for byte) and an Opus sample decoded after it.
import hashlib
av = [l for l in (docker / 'deps/av.txt').read_text().splitlines() if l.strip() and not l.startswith('#')]
assert av == ['av==19.1.0 --hash=sha256:11b038fd6a842030fb7d2bc9bb43c1fe3fe57009f98fe7c9ac9a5c26e1c4c190'
              ' --hash=sha256:b12898d1d6179ebd544e9b10b857396f9656cb654c3c2ae0056772c06c10ddf0'], av
patch = docker / 'patches/faster-whisper-av19.py'
assert hashlib.sha256(patch.read_bytes()).hexdigest() == \
    '7b697afd0e1a00001e28a1b8a8884d44f20920afefd6cbdef4595eca61c56f2f', 'faster-whisper-av19.py differs from the HA add-on'
flat = re.sub(r'\s+', ' ', dockerfile.replace('\\\n', ' '))
steps = ['"$UV" pip install --no-cache --no-deps --require-hashes --python /opt/hermes/.venv/bin/python3 -r /tmp/woow-deps/av.txt',
         'assert v == ["19.1.0"] and av.ffmpeg_version_info == "9.1"',
         '"$UV" cache clean av --cache-dir /opt/hermes/uv-cache',
         "test \"$(find /opt/hermes -name 'libavcodec*.so*' | wc -l)\" = 1",
         '/opt/hermes/.venv/bin/python3 -I /tmp/woow-patches/faster-whisper-av19.py &&',
         '/opt/hermes/.venv/bin/python3 -I /tmp/woow-patches/faster-whisper-av19.py --check',
         '-c:a libopus /tmp/woow-stt.ogg',
         'decode_audio("/tmp/woow-stt.ogg")']
at = [flat.find(step) for step in steps]
assert -1 not in at, [s for s, i in zip(steps, at) if i == -1]
assert at == sorted(at), 'PyAV steps out of order'
assert 'av==' not in dockerfile, 'pin av in docker/deps/av.txt only'
PY
echo "runtime release contract: PASS"
