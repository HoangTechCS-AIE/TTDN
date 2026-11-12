# ChatHRMS

ChatHRMS gồm:

- `backend`: FastAPI + SQLite + ChromaDB
- `minio`: object storage cho tài liệu upload
- `frontend`: Next.js
- `publics`: bộ tài liệu `.docx` được index vào knowledge base khi backend khởi động

## Chạy bằng Docker

### 1. Chuẩn bị file môi trường

```bash
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
```

Tạo thêm `.env` ở thư mục gốc (xem block `.env (repository root)` trong `.env_example`) nếu muốn đổi port hoặc mật khẩu MinIO. Không bắt buộc — bỏ qua thì stack chạy ở `3000/8000/9000/9001`.

Biến cần kiểm tra trước khi deploy:

- `backend/.env`
  - `OPENAI_API_KEY_OAUTH`
  - `SECRET_KEY`
- `.env` (gốc)
  - `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`: đổi trước khi mở ra ngoài localhost
  - `CORS_ALLOW_ORIGINS`: chỉ set khi truy cập qua domain/IP public

### 1b. Cấu hình port — chỉ sửa một chỗ

`.env` ở thư mục gốc là **nguồn duy nhất** cho port và thông tin đăng nhập MinIO:

```bash
FRONTEND_PORT=3200
BACKEND_PORT=8200
MINIO_API_PORT=9200
MINIO_CONSOLE_PORT=9201
```

`docker-compose.yml` tự suy ra phần còn lại, nên không nơi nào lặp lại số port:

| Suy ra từ | Đi tới |
|---|---|
| `FRONTEND_PORT` | `CORS_ALLOW_ORIGINS` của backend |
| `BACKEND_PORT` | build arg `NEXT_PUBLIC_API_PORT` của frontend |
| `MINIO_ROOT_USER` / `_PASSWORD` | credential của cả service `minio` lẫn backend |

`./start.sh` và `./run_all_server` cũng đọc chính file này (qua `scripts/load-env.sh`), nên chạy trực tiếp trên host hay chạy Docker đều dùng cùng port. Biến export sẵn trong shell vẫn thắng, ví dụ `BACKEND_PORT=9999 ./run_all_server`.

Lưu ý: `NEXT_PUBLIC_*` được nhúng vào bundle lúc **build**, nên sau khi đổi `BACKEND_PORT` phải build lại frontend:

```bash
docker compose up -d --build frontend
```

Các giá trị `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `CORS_ALLOW_ORIGINS` trong `backend/.env` chỉ dùng khi chạy backend trực tiếp trên host — chạy bằng Docker Compose thì chúng bị ghi đè từ `.env` gốc.

### 2. Build và chạy

```bash
docker compose up -d --build
```

Truy cập:

- Frontend: `http://<server-ip>:3000`
- Backend docs: `http://<server-ip>:8000/docs`
- MinIO console: `http://<server-ip>:9001`

### 3. Xem log

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f minio
```

### 4. Dừng dịch vụ

```bash
docker compose down
```

Nếu muốn xóa luôn volume dữ liệu SQLite/Chroma/upload:

```bash
docker compose down -v
```

## Dữ liệu mẫu cho tester

Database mới tạo không có nhân viên nào. Nạp bộ dữ liệu mẫu cố định (10 nhân viên, phép năm 2026, chấm công 01/10–06/11/2026, 16 ticket):

```bash
docker compose exec backend python scripts/seed_demo_data.py --reset
# hoặc chạy trực tiếp: cd backend && python scripts/seed_demo_data.py --reset
```

`--reset` xóa toàn bộ bảng (kể cả lịch sử chat) rồi nạp lại. Nên chạy trước mỗi đợt test để kết quả lặp lại được. Script sẽ hỏi 2 mật khẩu (ẩn ký tự khi gõ): một cho admin `ADMIN01`, `HR01`, một cho nhân viên `NV001`–`NV008`. Có thể truyền thẳng bằng `--admin-password` / `--password`.

## Đăng nhập

Đăng nhập cần mã nhân viên và mật khẩu (tối thiểu 8 ký tự). Admin đặt mật khẩu khi tạo nhân viên và đổi mật khẩu trong form sửa nhân viên. Tài khoản chưa có mật khẩu (nhân viên trong database tạo trước khi có tính năng này) không đăng nhập được cho tới khi admin đặt mật khẩu. Nếu chưa admin nào có mật khẩu:

```bash
docker compose exec backend python scripts/restore_admin.py   # tạo lại / đặt mật khẩu cho ADMIN01
```

Admin đổi endpoint, API key và model của LLM chat ở tab LLM trong trang admin; giá trị đã lưu ghi đè các biến môi trường `OPENAI_*` và có hiệu lực ngay ở câu chat tiếp theo (embedding vẫn dùng biến môi trường).

Response của `POST /api/chat` có thêm trường `trace` (`route`, `tools`, `duration_ms`, và `context` là các đoạn tài liệu tìm được để trả lời) để tool test đo metric và judge chấm Groundedness.

## Swagger

Swagger UI có sẵn ở `/docs` của backend, spec JSON ở `/openapi.json` (import được vào Postman), luôn khớp code đang chạy. Bản cho tester: https://chathrms-api.htechcs.com/docs

## Dữ liệu được persist ở đâu

Docker Compose dùng volume `backend-data` mount vào:

```text
/app/backend/data
```

Volume này giữ lại:

- SQLite database
- ChromaDB index
- tài liệu upload từ admin
- object storage của MinIO

## File Docker đã thêm

- `docker-compose.yml`
- `backend/Dockerfile`
- `backend/requirements.txt`
- `frontend/Dockerfile`

## Chạy test backend

Test dùng dependency riêng trong `backend/requirements-dev.txt` (image production chỉ cài `requirements.txt`).

```bash
python -m pip install -r backend/requirements-dev.txt
cd backend
python -m pytest
```

`backend/pytest.ini` đã giới hạn discovery trong `backend/tests/`, nên các script thử nghiệm cũ ở `backend/` (`test_agent.py`, `test_rag.py`, `test_questions.py`, `test_docx_iter.py`) không bị nhặt vào suite.

## Ghi chú MinIO

- Khi chạy backend trực tiếp trên host, giữ `MINIO_ENDPOINT=localhost:9000` trong `backend/.env`.
- Khi chạy bằng Docker Compose, service `backend` được override sang `MINIO_ENDPOINT=minio:9000` tự động.
- Tài khoản mặc định của MinIO trong stack local:
  - username: `minioadmin`
  - password: `minioadmin`

## Ghi chú deploy

- Frontend được build theo chế độ Next.js `standalone`.
- Nếu thay đổi `frontend/.env.local`, cần build lại image frontend:

```bash
docker compose up -d --build frontend
```

- Lần chạy đầu tiên backend có thể mất thêm thời gian để tạo SQLite schema và index tài liệu trong thư mục `publics`.

## Deploy lên server

Repo không có CI/CD: deploy bằng tay bằng script `deploy/server/deploy.sh` chạy trên server.

### 1. Chuẩn bị server một lần

Cài tối thiểu:

```bash
sudo apt update
sudo apt install -y git docker.io docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Đăng xuất/đăng nhập lại sau khi thêm user vào group `docker`.

Repo GitHub là private: tạo SSH key trên server và add public key vào repo ở `Settings > Deploy keys` (chỉ cần quyền đọc) để server `git pull` được.

Tạo thư mục deploy và clone repo:

```bash
mkdir -p ~/apps
git clone git@github.com:HoangTechCS-AIE/TTDN.git ~/apps/chathrms
cd ~/apps/chathrms
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
```

Sau đó sửa `backend/.env` và `frontend/.env.local` bằng giá trị production thật.

Nếu server đã có service khác chạy trên `3000` hoặc `8000`, tạo file `.env` ở root repo để đổi port public. Đây là chỗ duy nhất cần sửa — CORS của backend và `NEXT_PUBLIC_API_PORT` của frontend tự suy ra từ đây (xem mục 1b):

```bash
cat > .env <<'EOF'
FRONTEND_PORT=3006
BACKEND_PORT=8012
MINIO_API_PORT=9006
MINIO_CONSOLE_PORT=9007

MINIO_ROOT_USER=<đổi-đi>
MINIO_ROOT_PASSWORD=<đổi-đi>
EOF
```

Khi truy cập qua domain hoặc IP public, thêm origin thật vào cùng file đó:

```bash
CORS_ALLOW_ORIGINS=http://<server-ip-or-domain>:3006
```

### 2. Deploy

SSH vào server rồi chạy:

```bash
DEPLOY_PATH=~/apps/chathrms bash ~/apps/chathrms/deploy/server/deploy.sh
```

Script sẽ:

1. kiểm tra repo trên server là working tree sạch
2. `git fetch` và `git pull --ff-only`
3. chạy `docker compose up -d --build --remove-orphans`
4. in trạng thái container sau deploy

Nếu server không có `docker compose` plugin và cũng không có `docker-compose`, script sẽ tự fallback sang image `docker/compose`.

### 3. Lưu ý vận hành

- Repo trên server nên là một checkout chuyên cho deploy, không sửa tay trong đó.
- Nếu working tree trên server bị bẩn, script sẽ dừng có chủ đích để tránh overwrite nhầm.
