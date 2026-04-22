# ChatHRMS

ChatHRMS gồm:

- `backend`: FastAPI + SQLite + ChromaDB
- `frontend`: Next.js
- `publics`: bộ tài liệu `.docx` được index vào knowledge base khi backend khởi động

## Chạy bằng Docker

### 1. Chuẩn bị file môi trường

Backend:

```bash
cp backend/.env.example backend/.env
```

Frontend:

```bash
cp frontend/.env.local.example frontend/.env.local
```

Biến cần kiểm tra trước khi deploy:

- `backend/.env`
  - `OPENAI_API_KEY_OAUTH`
  - `SECRET_KEY`
  - `CORS_ALLOW_ORIGINS`: thêm domain/IP thật của server nếu người dùng truy cập từ public IP hoặc domain
- `frontend/.env.local`
  - `NEXT_PUBLIC_API_URL`: để trống nếu frontend gọi `http://<current-host>:8000`
  - `NEXT_PUBLIC_API_PORT`: mặc định `8000`

### 2. Build và chạy

```bash
docker compose up -d --build
```

Truy cập:

- Frontend: `http://<server-ip>:3000`
- Backend docs: `http://<server-ip>:8000/docs`

### 3. Xem log

```bash
docker compose logs -f backend
docker compose logs -f frontend
```

### 4. Dừng dịch vụ

```bash
docker compose down
```

Nếu muốn xóa luôn volume dữ liệu SQLite/Chroma/upload:

```bash
docker compose down -v
```

## Dữ liệu được persist ở đâu

Docker Compose dùng volume `backend-data` mount vào:

```text
/app/backend/data
```

Volume này giữ lại:

- SQLite database
- ChromaDB index
- tài liệu upload từ admin

## File Docker đã thêm

- `docker-compose.yml`
- `backend/Dockerfile`
- `backend/requirements.txt`
- `frontend/Dockerfile`

## Ghi chú deploy

- Frontend được build theo chế độ Next.js `standalone`.
- Nếu thay đổi `frontend/.env.local`, cần build lại image frontend:

```bash
docker compose up -d --build frontend
```

- Lần chạy đầu tiên backend có thể mất thêm thời gian để tạo SQLite schema và index tài liệu trong thư mục `publics`.
