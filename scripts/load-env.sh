#!/usr/bin/env bash
# Load the repository-root .env into the environment.
#
# Sourced by ./start.sh and ./run_all_server so the host scripts read the same
# port definitions docker-compose.yml uses — the root .env stays the single
# source of truth.
#
# Precedence matches docker compose: a variable already present in the
# environment WINS over the file, so ad-hoc overrides keep working:
#   BACKEND_PORT=9999 ./run_all_server
#
# Usage:  load_root_env "/path/to/repo/.env"

load_root_env() {
    local file="$1"
    local line key value

    [[ -f "$file" ]] || return 0

    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%$'\r'}"                        # tolerate CRLF
        [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
        [[ "$line" == *=* ]] || continue

        key="${line%%=*}"
        value="${line#*=}"

        key="${key#"${key%%[![:space:]]*}"}"        # trim leading space
        key="${key%"${key##*[![:space:]]}"}"        # trim trailing space
        key="${key#export }"

        [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue

        # Already set in the environment -> leave it alone.
        [[ -n "${!key+x}" ]] && continue

        # Strip one layer of matching quotes, if present.
        if [[ "$value" == \"*\" || "$value" == \'*\' ]]; then
            value="${value:1:${#value}-2}"
        fi

        export "$key=$value"
    done < "$file"
}
