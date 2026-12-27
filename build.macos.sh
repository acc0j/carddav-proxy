#!/usr/bin/env zsh

REGISTRY="registry.acacia0.com"
REPOSITORY="carddav-proxy"
TAG="4"

IMAGE="${REGISTRY}/${REPOSITORY}:${TAG}"

docker build --pull --platform=linux/amd64 --tag="${IMAGE}" .
docker push "${IMAGE}"

docker tag "${IMAGE}" "vojeroen/${REPOSITORY}:${TAG}"
docker tag "${IMAGE}" "vojeroen/${REPOSITORY}:latest"
docker push "vojeroen/${REPOSITORY}:${TAG}"
docker push "vojeroen/${REPOSITORY}:latest"
