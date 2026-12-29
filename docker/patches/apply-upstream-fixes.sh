#!/bin/sh
# Apply the upstream hermes-agent 1.0.1 security fix (Dashboard) to the pinned
# v0.23.6 runtime. Every step is fatal: the input files, the diff itself and
# the patched output are all checked against fixed SHA-256 pins, so a changed
# base image or a partial apply fails the image build instead of shipping.
set -eu
PATCHES=${PATCHES:-/tmp/woow-patches}
HERMES_ROOT=${HERMES_ROOT:-/opt/hermes}
STAMP_DIR=${STAMP_DIR:-/etc/woow}
DIFF=hermes-0.23.6-upstream-1.0.1-dashboard.diff
DIFF_SHA256=fa554d01ef7449762ea27e24de8e548298bce7adcc51eb9d3218a3e55383370f

echo "$DIFF_SHA256  $PATCHES/$DIFF" | sha256sum --strict -c -
cd "$HERMES_ROOT"
sha256sum --strict -c "$PATCHES/upstream-fixes.pre.sha256"
git apply --verbose "$PATCHES/$DIFF"
sha256sum --strict -c "$PATCHES/upstream-fixes.post.sha256"
# No stale bytecode may shadow the patched sources.
find hermes_cli -name '__pycache__' -type d -prune -exec sh -c \
  'rm -f "$1"/web_git.*.pyc "$1"/middleware.*.pyc' _ {} \;
chmod a+r hermes_cli/web_git.py hermes_cli/dashboard_auth/middleware.py
mkdir -p "$STAMP_DIR"
cp "$PATCHES/upstream-fixes.post.sha256" "$STAMP_DIR/hermes-upstream-fixes.sha256"
echo "upstream fixes applied and verified"
