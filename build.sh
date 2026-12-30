#!/usr/bin/env bash
set -euo pipefail

REGISTRY="registry.acacia0.com"
REPOSITORY="carddav-proxy"
TAG="4"

IMAGE="${REGISTRY}/${REPOSITORY}:${TAG}"
PUBLIC_IMAGE="vojeroen/${REPOSITORY}"

BUILDER="multiarch"

# Docker's default builder can't build for multiple platforms at once, so use a dedicated one.
docker buildx inspect "${BUILDER}" >/dev/null 2>&1 ||
    docker buildx create --name="${BUILDER}" --driver=docker-container

# Pushes all tags, each containing both builds, and only if both succeed.
docker buildx build --builder="${BUILDER}" --pull --push \
    --platform=linux/amd64,linux/arm64 \
    --tag="${IMAGE}" --tag="${PUBLIC_IMAGE}:${TAG}" --tag="${PUBLIC_IMAGE}:latest" .
