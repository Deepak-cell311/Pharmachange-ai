#!/usr/bin/env bash
# Run on an authorized Docker host, after manually reviewing the release.
# Pull only immutable version tags chosen by the operator.
set -euo pipefail
: "${IMAGE_PREFIX:?Set the GHCR image prefix, e.g. ghcr.io/owner/pharmachange-ai}"
: "${RELEASE_TAG:?Set the approved release, e.g. v0.1.0}"
if [[ ! "$RELEASE_TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo 'Invalid release tag' >&2; exit 1
fi
docker compose -f compose.yaml -f compose.release.yaml config --quiet
docker compose -f compose.yaml -f compose.release.yaml pull
docker compose -f compose.yaml -f compose.release.yaml up -d --no-build --wait
docker compose -f compose.yaml -f compose.release.yaml ps
