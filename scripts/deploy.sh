#!/usr/bin/env bash
# Server-side deployment: pull the new image, restart, verify health, roll back on failure.
# Usage: IMAGE=ghcr.io/<owner>/<repo> IMAGE_TAG=<git-sha> bash deploy.sh
set -euo pipefail

: "${IMAGE:?IMAGE is required}"
: "${IMAGE_TAG:?IMAGE_TAG is required}"
COMPOSE="docker compose -f docker-compose.prod.yml"
HEALTH_URL="http://127.0.0.1:${API_PORT:-8000}/health/ready"
STATE_FILE=".deployed_tag"

if [[ ! -f .env ]]; then
  echo "ERROR: .env not found in $(pwd). Create it from .env.example first." >&2
  exit 1
fi

previous_tag="$(cat "$STATE_FILE" 2>/dev/null || true)"

wait_healthy() {
  for _ in $(seq 30); do
    if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  return 1
}

echo "==> Deploying $IMAGE:$IMAGE_TAG (previous: ${previous_tag:-none})"
export IMAGE IMAGE_TAG
$COMPOSE pull api
$COMPOSE up -d --remove-orphans

if wait_healthy; then
  echo "$IMAGE_TAG" > "$STATE_FILE"
  curl -fsS "$HEALTH_URL"
  echo
  echo "==> Deployment succeeded"
  docker image prune -f >/dev/null
  exit 0
fi

echo "ERROR: health check failed for $IMAGE_TAG" >&2
$COMPOSE logs --tail=50 api >&2 || true

if [[ -n "$previous_tag" ]]; then
  echo "==> Rolling back to $previous_tag" >&2
  IMAGE_TAG="$previous_tag" $COMPOSE up -d
  IMAGE_TAG="$previous_tag" wait_healthy && echo "==> Rollback succeeded" >&2
fi
exit 1
