
#!/usr/bin/env bash
set -Eeuo pipefail

IMAGE="${1:?Usage: deploy_blue_green.sh <image:tag>}"

UPSTREAM="nginx/active-upstream.conf"
HEALTH="http://127.0.0.1:8080/health"
BACKUP="$(mktemp)"

cleanup() {
    rm -f "$BACKUP"
}
trap cleanup EXIT

# Make sure the requested image is available locally.
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "ERROR: Docker image $IMAGE is not available locally."
    exit 1
fi

# Ensure the proxy is running.
docker compose up -d proxy

# Read the upstream currently loaded by the running Nginx process.
ACTIVE="$(
    docker compose exec -T proxy nginx -T 2>/dev/null |
    sed -nE 's/^[[:space:]]*server (blue|green):8000;.*/\1/p' |
    tail -n 1
)"

if [[ "$ACTIVE" != "blue" && "$ACTIVE" != "green" ]]; then
    echo "ERROR: Could not determine the active Nginx upstream."
    exit 1
fi

if [[ "$ACTIVE" == "blue" ]]; then
    NEW="green"
    PORT=8002
else
    NEW="blue"
    PORT=8001
fi

echo "Currently active: $ACTIVE"
echo "New candidate: $NEW"
echo "Deploying image: $IMAGE"

# Keep a copy of the current upstream configuration.
cp "$UPSTREAM" "$BACKUP"

# Start the inactive environment using the new image.
APP_IMAGE="$IMAGE" docker compose up -d --no-deps --no-build "$NEW"

# Wait for the candidate's Docker health check and HTTP health endpoint.
OK=0

for n in $(seq 1 18); do
    STATUS="$(
        docker inspect \
          --format='{{.State.Health.Status}}' \
          "mdcat-$NEW" 2>/dev/null || true
    )"

    if [[ "$STATUS" == "healthy" ]] &&
       curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null; then
        OK=1
        break
    fi

    echo "Waiting for $NEW to become healthy... ($n/18)"
    sleep 5
done

if [[ "$OK" != "1" ]]; then
    echo "ERROR: Candidate is unhealthy. Keeping $ACTIVE active."
    docker compose stop "$NEW" || true
    exit 1
fi

echo "Candidate health checks passed."

# Switch Nginx traffic to the candidate.
printf 'upstream active_backend { server %s:8000; }\n' "$NEW" > "$UPSTREAM"

if ! docker compose exec -T proxy nginx -t; then
    echo "ERROR: Nginx configuration test failed. Restoring $ACTIVE."
    cat "$BACKUP" > "$UPSTREAM"
    exit 1
fi

docker compose exec -T proxy nginx -s reload

# Verify that the public staging endpoint works after switching.
if ! curl -fsS "$HEALTH" >/dev/null; then
    echo "ERROR: Post-switch health check failed. Rolling back to $ACTIVE."

    cat "$BACKUP" > "$UPSTREAM"
    docker compose exec -T proxy nginx -t
    docker compose exec -T proxy nginx -s reload
    docker compose stop "$NEW" || true

    exit 1
fi

echo "SUCCESS: $NEW is now active."
echo "Previous environment $ACTIVE is retained for rollback."
