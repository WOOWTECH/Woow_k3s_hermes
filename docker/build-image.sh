#!/bin/bash
set -euo pipefail

# =============================================================
# Build Hermes Agent Custom Image
# =============================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKERFILE="${SCRIPT_DIR}/Dockerfile.hermes-agent"

REGISTRY="${REGISTRY:-ghcr.io}"
IMAGE_NAME="${IMAGE_NAME:-woowtech/woow-k3s-hermes-agent}"
TAG="${TAG:-0.23.6-woow2}"
HERMES_BASE_IMAGE="${HERMES_BASE_IMAGE:-docker.io/nousresearch/hermes-agent:v0.23.6@sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b}"
FULL_IMAGE="${REGISTRY}/${IMAGE_NAME}:${TAG}"

echo "============================================================"
echo "  Building Hermes Agent Custom Image"
echo "  Image: ${FULL_IMAGE}"
echo "============================================================"

# BuildKit (docker) or podman both set TARGETARCH, which the Dockerfile needs.
if command -v docker &>/dev/null; then
    BUILDER=docker
    export DOCKER_BUILDKIT=1
elif command -v podman &>/dev/null; then
    BUILDER=podman
else
    BUILDER=
fi

if [ -n "$BUILDER" ]; then
    "$BUILDER" build \
        --build-arg "HERMES_BASE_IMAGE=${HERMES_BASE_IMAGE}" \
        --tag "${FULL_IMAGE}" \
        --file "${DOCKERFILE}" \
        "${SCRIPT_DIR}"
else
    echo "[FAIL] neither docker nor podman found."
    exit 1
fi

echo ""
echo "[OK] Image built: ${FULL_IMAGE}"

if [ "${PUSH:-false}" = "true" ]; then
    echo "[INFO] Pushing to ${REGISTRY}..."
    "$BUILDER" push "${FULL_IMAGE}"
    echo "[OK] Pushed: ${FULL_IMAGE}"
fi
