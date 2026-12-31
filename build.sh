#!/usr/bin/env bash
set -euo pipefail

REGISTRY="git.acacia0.com/acacia0"
REPOSITORY="carddav-proxy"
TAG="4"

IMAGE="${REGISTRY}/${REPOSITORY}:${TAG}"
PUBLIC_IMAGE="vojeroen/${REPOSITORY}"

BUILDER="multiarch"

# Docker's default builder can't build for multiple platforms at once, so use a dedicated one.
docker buildx inspect "${BUILDER}" >/dev/null 2>&1 ||
    docker buildx create --name="${BUILDER}" --driver=docker-container

# Runs the tests inside the image on both platforms, without reusing earlier results.
# A failure stops the script before anything is pushed.
docker buildx build --builder="${BUILDER}" --pull --target=test --no-cache-filter=test \
    --output=type=cacheonly --platform=linux/amd64,linux/arm64 .

# Pushes all tags, each containing both builds, and only if both succeed.
docker buildx build --builder="${BUILDER}" --pull --push \
    --platform=linux/amd64,linux/arm64 \
    --tag="${IMAGE}" --tag="${PUBLIC_IMAGE}:${TAG}" --tag="${PUBLIC_IMAGE}:latest" .
