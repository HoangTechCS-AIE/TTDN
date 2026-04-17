#!/bin/bash

# Tăng giới hạn file mở để fix lỗi OS Error 24 (Too many open files)
ulimit -n 65536

echo "🚀 Khởi động hệ thống ChatHRMS..."

# Hàm bắt tín hiệu Ctrl+C để dọn dẹp tiến trình con
cleanup() {
    echo ""
    echo "🛑 Đang tắt các dịch vụ..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit
}

# Đăng ký hàm cleanup khi nhận SIGINT (Ctrl+C)
trap cleanup SIGINT

# 1. Chạy Backend (FastAPI) trong background với môi trường Conda
echo "📦 Khởi chạy Backend tại Port 8000..."
cd backend
/home/hahoang/miniconda3/envs/chathrms/bin/uvicorn app.main:app --port 8000 &
BACKEND_PID=$!
cd ..

# 2. Chạy Frontend (Next.js) trong background
echo "🎨 Khởi chạy Frontend tại Port 3000..."
cd frontend
npm run start &
FRONTEND_PID=$!
cd ..

echo "=================================================="
echo "✅ Hệ thống đã sẵn sàng!"
echo "👉 Frontend (Client): http://localhost:3000"
echo "👉 Backend (API):    http://localhost:8000/docs"
echo "💡 Bấm Ctrl+C để dừng tất cả dịch vụ."
echo "=================================================="

# Lệnh wait giúp script không bị thoát ngay, chờ các tiến trình con
wait
