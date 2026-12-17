#!/usr/bin/env bash
set -Eeuo pipefail
IMAGE="${1:?Usage: deploy_blue_green.sh <image:tag>}"
STATE=.active_color; UPSTREAM=nginx/active-upstream.conf; BACKUP=$(mktemp)
HEALTH=http://127.0.0.1:8080/health
ACTIVE=blue; [[ -f "$STATE" ]] && ACTIVE=$(cat "$STATE")
if [[ "$ACTIVE" == blue ]]; then NEW=green; else NEW=blue; fi
cp "$UPSTREAM" "$BACKUP"; trap 'rm -f "$BACKUP"' EXIT
echo "Current=$ACTIVE; candidate=$NEW; image=$IMAGE"
docker pull "$IMAGE"
APP_IMAGE="$IMAGE" docker compose up -d --no-deps "$NEW"
PORT=8001; [[ "$NEW" == green ]] && PORT=8002
OK=0
for n in $(seq 1 18); do
 STATUS=$(docker inspect --format='{{.State.Health.Status}}' "mdcat-$NEW" 2>/dev/null || true)
 if [[ "$STATUS" == healthy ]] && curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null; then OK=1; break; fi
 sleep 5
done
if [[ "$OK" != 1 ]]; then echo "Candidate unhealthy; old color remains active."; docker compose stop "$NEW" || true; exit 1; fi
printf 'upstream active_backend { server %s:8000; }\n' "$NEW" > "$UPSTREAM"
docker compose exec -T proxy nginx -t
docker compose exec -T proxy nginx -s reload
if ! curl -fsS "$HEALTH" >/dev/null; then
 echo "Post-switch check failed: rolling back to $ACTIVE"; cp "$BACKUP" "$UPSTREAM"; docker compose exec -T proxy nginx -t; docker compose exec -T proxy nginx -s reload; docker compose stop "$NEW" || true; exit 1
fi
echo "$NEW" > "$STATE"; echo "Success: $NEW is active. Previous $ACTIVE is retained for rollback."
