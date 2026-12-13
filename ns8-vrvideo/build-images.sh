#!/usr/bin/env bash
set -euo pipefail

REPO_PREFIX="${REPO_PREFIX:-ghcr.io/generablack}"
TAG="${IMAGETAG:-1.0.0}"
APP_IMAGE="${REPO_PREFIX}/vrvideo-app:${TAG}"
MODULE_IMAGE="${REPO_PREFIX}/vrvideo:${TAG}"

CONTAINER_CLI="${CONTAINER_CLI:-podman}"
if ! command -v "${CONTAINER_CLI}" >/dev/null 2>&1; then
  CONTAINER_CLI="docker"
fi

echo "Building backend image: ${APP_IMAGE}"
"${CONTAINER_CLI}" build -f backend/Containerfile -t "${APP_IMAGE}" backend

echo "Building NS8 Cockpit UI"
if [ -d "ui" ]; then
  if [ -f "ui/package-lock.json" ]; then
    (cd ui && npm ci --legacy-peer-deps --no-audit --no-fund && npm run build)
  else
    (cd ui && npm install --legacy-peer-deps --no-audit --no-fund && npm run build)
  fi
fi

echo "Building NS8 module image: ${MODULE_IMAGE}"
"${CONTAINER_CLI}" build \
  --build-arg "APP_IMAGE=${APP_IMAGE}" \
  -f Dockerfile \
  -t "${MODULE_IMAGE}" \
  .

echo "Done: ${MODULE_IMAGE} (app: ${APP_IMAGE})"
