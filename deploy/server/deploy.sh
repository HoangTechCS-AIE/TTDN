#!/usr/bin/env bash

set -Eeuo pipefail

log() {
    printf '[deploy] %s\n' "$*"
}

fail() {
    printf '[deploy] %s\n' "$*" >&2
    exit 1
}

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || fail "Missing required command: $1"
}

: "${DEPLOY_PATH:?DEPLOY_PATH is required}"
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"

require_cmd git
require_cmd docker

if docker compose version >/dev/null 2>&1; then
    COMPOSE_CMD=(docker compose)
elif command -v docker-compose >/dev/null 2>&1 && docker-compose version --short 2>/dev/null | grep -q '^2\.'; then
    COMPOSE_CMD=(docker-compose)
else
    log "Compose v2 binary was not found, using docker/compose container fallback"
    COMPOSE_CMD=(
        docker run --rm
        -v /var/run/docker.sock:/var/run/docker.sock
        -v "$PWD":"$PWD"
        -w "$PWD"
        docker/compose:2.29.7
    )
fi

[[ -d "$DEPLOY_PATH" ]] || fail "Deploy path does not exist: $DEPLOY_PATH"

cd "$DEPLOY_PATH"

[[ -d .git ]] || fail "Deploy path is not a git repository: $DEPLOY_PATH"
[[ -f docker-compose.yml ]] || fail "docker-compose.yml was not found in $DEPLOY_PATH"
[[ -f backend/.env ]] || fail "Missing backend/.env on the server"
[[ -f frontend/.env.local ]] || fail "Missing frontend/.env.local on the server"

if ! git diff --quiet || ! git diff --cached --quiet; then
    fail "Deploy checkout has local tracked changes. Use a dedicated clean checkout for deploys."
fi

if [[ -n "$(git ls-files --others --exclude-standard)" ]]; then
    fail "Deploy checkout has untracked files. Clean the working tree before deploying."
fi

log "Fetching branch ${DEPLOY_BRANCH} from origin"
git fetch --prune origin "$DEPLOY_BRANCH"

if git show-ref --verify --quiet "refs/heads/${DEPLOY_BRANCH}"; then
    git checkout "$DEPLOY_BRANCH"
else
    git checkout -b "$DEPLOY_BRANCH" "origin/$DEPLOY_BRANCH"
fi

log "Pulling latest code"
git pull --ff-only origin "$DEPLOY_BRANCH"

log "Building and restarting containers"
"${COMPOSE_CMD[@]}" up -d --build --remove-orphans

log "Current container status"
"${COMPOSE_CMD[@]}" ps

log "Deploy completed"
