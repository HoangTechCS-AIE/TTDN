#!/bin/bash

set -u

# Tăng giới hạn file mở để fix lỗi OS Error 24 (Too many open files)
ulimit -n 65536

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"

# Ports come from the root .env so Docker and the host scripts agree.
# An already-exported shell variable still wins, e.g. BACKEND_PORT=9999 ./start.sh
# shellcheck source=scripts/load-env.sh
source "$REPO_ROOT/scripts/load-env.sh"
load_root_env "$REPO_ROOT/.env"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

# Next.js inlines NEXT_PUBLIC_* from the real environment, which outranks
# frontend/.env.local — this keeps the browser pointed at BACKEND_PORT.
export NEXT_PUBLIC_API_PORT="$BACKEND_PORT"

# Override with UVICORN_BIN=... if your interpreter lives elsewhere.
BACKEND_BIN="${UVICORN_BIN:-$(command -v uvicorn || echo uvicorn)}"

# Bind host: 0.0.0.0 = cho phép truy cập từ mạng LAN
BIND_HOST="0.0.0.0"

# Auto-detect LAN IP (lấy IP đầu tiên không phải 127.0.0.1 và docker)
LAN_IP=$(ip -4 addr show | grep 'inet ' | grep -v '127.0.0.1' | grep -v 'docker' | grep -v 'br-' | awk '{print $2}' | cut -d/ -f1 | head -n 1)
LAN_IP="${LAN_IP:-localhost}"

BACKEND_PID=""
FRONTEND_PID=""
STARTED_BACKEND=0
STARTED_FRONTEND=0

echo "🚀 Khởi động hệ thống ChatHRMS..."
echo "🌐 IP mạng LAN: $LAN_IP"

get_listen_pid() {
    local port="$1"
    local pid

    pid="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null | head -n 1)"
    if [[ -n "$pid" ]]; then
        echo "$pid"
        return
    fi

    if command -v ss >/dev/null 2>&1; then
        ss -ltnp "sport = :$port" 2>/dev/null \
            | awk 'NR > 1 && match($0, /pid=[0-9]+/) { print substr($0, RSTART+4, RLENGTH-4); exit }'
    fi
}

get_process_cmd() {
    local pid="$1"
    ps -p "$pid" -o command= 2>/dev/null
}

get_process_cwd() {
    local pid="$1"
    readlink "/proc/$pid/cwd" 2>/dev/null || true
}

is_chathrms_backend() {
    local pid="$1"
    local cmd cwd
    cmd="$(get_process_cmd "$pid")"
    cwd="$(get_process_cwd "$pid")"
    [[ -n "$cmd" && "$cmd" == *"uvicorn"* && "$cmd" == *"app.main:app"* && "$cwd" == "$BACKEND_DIR" ]]
}

is_chathrms_frontend() {
    local pid="$1"
    local cmd cwd
    cmd="$(get_process_cmd "$pid")"
    cwd="$(get_process_cwd "$pid")"
    [[ -n "$cmd" && "$cmd" == *"next"* && "$cwd" == "$FRONTEND_DIR" ]]
}

cleanup() {
    echo ""
    echo "🛑 Đang tắt các dịch vụ..."

    if [[ "$STARTED_BACKEND" -eq 1 && -n "$BACKEND_PID" ]]; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi

    if [[ "$STARTED_FRONTEND" -eq 1 && -n "$FRONTEND_PID" ]]; then
        kill "$FRONTEND_PID" 2>/dev/null || true
    fi

    exit
}

abort_startup() {
    local message="$1"
    echo "❌ $message"

    if [[ "$STARTED_BACKEND" -eq 1 && -n "$BACKEND_PID" ]]; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi

    if [[ "$STARTED_FRONTEND" -eq 1 && -n "$FRONTEND_PID" ]]; then
        kill "$FRONTEND_PID" 2>/dev/null || true
    fi

    exit 1
}

trap cleanup SIGINT SIGTERM

start_backend() {
    local existing_pid
    existing_pid="$(get_listen_pid "$BACKEND_PORT")"

    echo "📦 Khởi chạy Backend tại Port $BACKEND_PORT..."

    if [[ -n "$existing_pid" ]]; then
        if is_chathrms_backend "$existing_pid"; then
            echo "ℹ️ Backend ChatHRMS đã chạy sẵn trên port $BACKEND_PORT (PID $existing_pid), sẽ reuse."
            return
        fi

        abort_startup "Port $BACKEND_PORT đang bị tiến trình khác chiếm (PID $existing_pid): $(get_process_cmd "$existing_pid")"
    fi

    (
        cd "$BACKEND_DIR" || exit 1
        "$BACKEND_BIN" app.main:app --host "$BIND_HOST" --port "$BACKEND_PORT"
    ) &
    BACKEND_PID=$!
    STARTED_BACKEND=1

    sleep 1
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
        abort_startup "Backend khởi động thất bại."
    fi
}

start_frontend() {
    local existing_pid
    existing_pid="$(get_listen_pid "$FRONTEND_PORT")"

    echo "🎨 Khởi chạy Frontend tại Port $FRONTEND_PORT..."

    if [[ -n "$existing_pid" ]]; then
        if is_chathrms_frontend "$existing_pid"; then
            echo "ℹ️ Frontend ChatHRMS đã chạy sẵn trên port $FRONTEND_PORT (PID $existing_pid), sẽ reuse."
            return
        fi

        abort_startup "Port $FRONTEND_PORT đang bị tiến trình khác chiếm (PID $existing_pid): $(get_process_cmd "$existing_pid")"
    fi

    (
        cd "$FRONTEND_DIR" || exit 1
        npm run start -- --hostname "$BIND_HOST" --port "$FRONTEND_PORT"
    ) &
    FRONTEND_PID=$!
    STARTED_FRONTEND=1

    sleep 1
    if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
        abort_startup "Frontend khởi động thất bại."
    fi
}

start_backend
start_frontend

echo "=================================================="
echo "✅ Hệ thống đã sẵn sàng!"
echo ""
echo "  📌 Truy cập cục bộ (local):"
echo "     Frontend: http://localhost:$FRONTEND_PORT"
echo "     Backend:  http://localhost:$BACKEND_PORT/docs"
echo ""
echo "  🌐 Truy cập từ mạng công ty (LAN):"
echo "     Frontend: http://$LAN_IP:$FRONTEND_PORT"
echo "     Backend:  http://$LAN_IP:$BACKEND_PORT/docs"
echo ""
echo "  💡 Chia sẻ link trên cho đồng nghiệp trong cùng mạng"
echo "  💡 Bấm Ctrl+C để dừng tất cả dịch vụ."
echo "=================================================="

wait
