# HANGUL FLOW — Sổ tay quản trị và vận hành

> Cập nhật: 2026-12-12
>
> Tài liệu này dành cho quản trị viên vận hành HANGUL FLOW: triển khai, tài khoản,
> database, Gemini AI, sao lưu, kiểm tra lỗi và quy trình phát hành.

---

## 1. Trạng thái hiện tại

### Đã xác minh

| Hạng mục | Trạng thái |
|---|---|
| Backend FastAPI trên Render | Đang hoạt động |
| PostgreSQL production | Neon, database `neondb` |
| Gemini AI | Đã bật (`ai_enabled: true`) |
| Admin production | `duyhung24` — đã tồn tại và đăng nhập thành công |
| GitHub | Code đã push lên branch `main` |
| Backend tests | 81/81 pass tại máy phát triển |
| Frontend build | Pass tại máy phát triển |
| Neon connection pool | `pool_pre_ping=True`, `pool_recycle=300` |

### Các URL đã xác minh

- **Backend/API:** https://hangul-flow.onrender.com
- **Health:** https://hangul-flow.onrender.com/api/v1/health
- **Swagger UI:** https://hangul-flow.onrender.com/docs
- **OpenAPI JSON:** https://hangul-flow.onrender.com/openapi.json
- **GitHub:** https://github.com/hungxuoi24-del/hangul_flow
- **Render logs:** https://dashboard.render.com/web/srv-dce3dvkipgvc73ckolog/logs?t=app&r=1h
- **Neon SQL Editor:** https://console.neon.tech/app/projects/polished-heart-19820987/branches/br-bold-art-bi897678/sql-editor?database=neondb
- **Google AI Studio API keys:** https://aistudio.google.com/api-keys

### URL frontend

**Chưa có URL frontend Vercel nào được xác minh trong workspace.** Không sử dụng
`https://hangul-flow.vercel.app` hoặc tên tương tự nếu Vercel chưa cấp đúng domain đó.

Sau khi deploy frontend, lấy domain hiển thị trong Vercel và ghi vào đây:

```text
FRONTEND_URL=https://<domain-do-vercel-cap>
```

Frontend cần trỏ API về:

```text
VITE_API_BASE=https://hangul-flow.onrender.com
```

> Backend URL ở trên là link API, Swagger và health; chưa phải giao diện website cho
> người học. Giao diện website chỉ có sau khi deploy thư mục `frontend` lên Vercel
> hoặc một static hosting tương đương.

---

## 2. Kiến trúc production

```text
Người dùng
   |
   v
Frontend React/Vite trên Vercel
   |
   | HTTPS + cookie HttpOnly
   v
Backend FastAPI trên Render
   |                     \
   |                      \-- Google Gemini API (tùy chọn)
   v
PostgreSQL trên Neon
```

- Frontend không chứa database URL hoặc Gemini API key.
- Backend xác định user từ cookie phiên, không tin `user_id` do frontend gửi.
- Bài học, từ vựng, ngữ pháp, nhiệm vụ, lịch ôn và lịch sử luyện tập đều tách theo user.
- Gemini chỉ sinh nội dung; SRS và tính điểm vẫn chạy ở backend.
- Quiz/kế hoạch hằng ngày có fallback không AI khi thiếu key hoặc hết quota.

---

## 3. Cấu hình Render

Mở Render Dashboard → service `hangul_flow` → **Environment**.

| Biến | Giá trị |
|---|---|
| `DATABASE_URL` | Connection string pooled của Neon |
| `GEMINI_API_KEY` | Key Gemini, không ghi vào GitHub hoặc file markdown |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` |
| `CORS_ORIGINS` | Domain frontend Vercel thật, ví dụ `https://ten-that.vercel.app` |
| `SECURE_COOKIES` | `true` |

`CORS_ORIGINS` có thể nhập một domain trực tiếp:

```text
https://ten-that.vercel.app
```

Hoặc nhiều domain:

```text
https://ten-that.vercel.app,https://domain-phu.example
```

Không đặt dấu `/` ở cuối domain.

### Cấu hình build

- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Gói: Render Free phù hợp nhóm 7–8 người, nhưng service có thể ngủ khi không có request.

### Deploy phiên bản mới

1. Commit và push lên `main`.
2. Render tự deploy; nếu không, chọn **Manual Deploy → Deploy latest commit**.
3. Chờ trạng thái **Live**.
4. Kiểm tra health:

```powershell
curl https://hangul-flow.onrender.com/api/v1/health
```

Kết quả mong đợi:

```json
{"status":"ok","app":"HANGUL FLOW"}
```

---

## 4. Deploy frontend lần đầu trên Vercel

Chỉ cần làm nếu chưa có domain giao diện người dùng.

1. Mở https://vercel.com và đăng nhập bằng GitHub.
2. Chọn **Add New → Project**.
3. Chọn repository `hungxuoi24-del/hangul_flow`.
4. Đặt **Root Directory** là `frontend`.
5. Framework: Vite.
6. Build Command: `npm run build`.
7. Thêm Environment Variable:

```text
VITE_API_BASE=https://hangul-flow.onrender.com
```

8. Nhấn **Deploy**.
9. Copy domain Vercel thật, ví dụ domain mà Vercel hiển thị, không tự đoán tên.
10. Quay lại Render, đặt:

```text
CORS_ORIGINS=<domain-Vercel-that>
```

11. Chờ Render redeploy rồi mở domain Vercel.

### Kiểm tra frontend

- Trang đăng nhập hiển thị.
- Đăng nhập được bằng admin.
- Không có lỗi CORS trong DevTools → Console/Network.
- Cookie phiên được lưu với `HttpOnly` và `Secure`.
- Refresh trang vẫn giữ phiên đăng nhập.

---

## 5. Migration database

Migration phải chạy trước lần đầu sử dụng database production hoặc sau khi có migration mới.

### Cách khuyến nghị: Render Shell

```bash
cd /opt/render/project/src/backend
python -m alembic upgrade head
```

Đường dẫn repository có thể khác; nếu lệnh `cd` lỗi, chạy `pwd` và `ls` để tìm thư mục `backend`.

### Kiểm tra migration hiện tại

```bash
python -m alembic current
python -m alembic heads
```

Không chạy `downgrade` trên production nếu chưa có bản sao lưu và kế hoạch khôi phục.

---

## 6. Quản lý tài khoản

### Tạo admin đầu tiên hoặc admin bổ sung

Trong Render Shell:

```bash
cd /opt/render/project/src/backend
python -m app.cli create-admin ten_admin
```

Nhập mật khẩu hai lần. Mật khẩu không hiển thị trên màn hình.

### Tạo người học bằng CLI

```bash
python -m app.cli create-user hocvien01 "Học viên 01"
```

### Liệt kê tài khoản

```bash
python -m app.cli list-users
```

### Đặt lại mật khẩu

```bash
python -m app.cli reset-password hocvien01
```

### Bật/tắt quyền admin

```bash
python -m app.cli set-admin hocvien01 on
python -m app.cli set-admin hocvien01 off
```

### Cách dùng giao diện

1. Đăng nhập bằng admin.
2. Mở **Cài đặt → Quản trị tài khoản**.
3. Tạo tài khoản cho từng người.
4. Gửi thông tin đăng nhập riêng tư, không gửi vào nhóm chung.
5. Yêu cầu người học đổi mật khẩu tại **Tài khoản** sau lần đăng nhập đầu.

Không có mật khẩu mặc định trong source code.

### Theo dõi hoạt động thành viên

Mở **Cài đặt → Quản trị tài khoản → nút "Theo dõi hoạt động"** — bảng tổng hợp
cho từng người dùng, dữ liệu thật từ database:

| Số liệu | Ý nghĩa |
|---|---|
| Từ vựng / Ngữ pháp | Tổng số mục người đó đã nhập |
| Luyện tập | Số lần trả lời bài tập (practice_logs) |
| Chính xác | Tỉ lệ đúng của các lần luyện |
| Nhiệm vụ | Đã hoàn thành / tổng số nhiệm vụ được giao |
| Buổi học hôm nay | Bước đang làm (1–7) hoặc "Học xong hôm nay" |
| Hoạt động cuối | Thời điểm luyện tập gần nhất (giờ VN) |

Endpoint tương ứng: `GET /api/v1/admin/users/activity` (chỉ admin, 403 với người thường).
Người không hoạt động 2 tuần trở lên sẽ hiện "Hoạt động cuối: —" — nên nhắc nhở.

---

## 7. Các chức năng AI

Trạng thái AI:

```text
GET https://hangul-flow.onrender.com/api/v1/ai/status
```

Kết quả hiện tại đã xác minh:

```json
{"ai_enabled":true}
```

Các endpoint:

| Endpoint | Chức năng |
|---|---|
| `GET /api/v1/ai/status` | Kiểm tra Gemini đã bật chưa |
| `POST /api/v1/ai/extract-lesson` | Nhận diện ảnh bài học, trả bản nháp |
| `GET /api/v1/ai/quiz/lesson/{lesson_id}` | Tạo quiz từ bài đã xác nhận |
| `POST /api/v1/ai/daily-plan` | Tạo kế hoạch học hằng ngày |
| `POST /api/v1/ai/explain` | Giải thích câu trả lời sai bằng tiếng Việt |

### Quy tắc an toàn AI

- Không đưa Gemini key vào frontend.
- Không đưa key vào Git, README, issue, screenshot hoặc tài liệu quản trị.
- Kết quả nhận diện ảnh phải được người dùng kiểm tra trước khi lưu.
- Khi hết quota, quiz và kế hoạch dùng fallback nội bộ.
- Nếu Gemini không khả dụng, tính năng học thông thường vẫn hoạt động.

---

## 8. Checklist kiểm tra sau mỗi lần deploy

### Backend

- [ ] `/api/v1/health` trả HTTP 200.
- [ ] `/docs` mở được.
- [ ] `/api/v1/ai/status` trả đúng trạng thái.
- [ ] Không có lỗi lặp lại trong Render Logs.
- [ ] Không có lỗi `relation does not exist`.
- [ ] Không có lỗi SSL database kéo dài.

### Đăng nhập

- [ ] Đăng nhập đúng thành công.
- [ ] Đăng nhập sai không làm lộ tài khoản tồn tại.
- [ ] Sai 5 lần thì khóa tạm thời.
- [ ] Đăng xuất xong không truy cập được API cần đăng nhập.
- [ ] Đổi mật khẩu làm mất các phiên cũ phù hợp.
- [ ] Đăng nhập trên iPhone/iPad (Safari) giữ được phiên sau khi reload —
  kiểm tra vercel.json còn rewrite `/api/*` sang Render (cùng origin,
  cookie first-party; Safari chặn cookie bên thứ ba).

### Phân quyền dữ liệu

- [ ] User A tạo bài học.
- [ ] User B không nhìn thấy bài của A.
- [ ] User B không đọc/sửa/xóa được bằng cách thay ID.
- [ ] User B không nhìn thấy nhiệm vụ, lịch ôn hoặc tiến độ của A.

### Luồng học

- [ ] Tạo bài học thủ công.
- [ ] Nhận diện ảnh trả bản nháp.
- [ ] Xác nhận bài học tạo nhiệm vụ.
- [ ] Quiz chấm điểm và cập nhật SRS.
- [ ] Luyện viết/luyện nghe hoạt động.
- [ ] Trang Ôn tập có nội dung sau khi luyện.
- [ ] Refresh trang không mất dữ liệu.
- [ ] Trên điện thoại đăng nhập và làm quiz được.

---

## 9. Sao lưu và khôi phục Neon

Thực hiện sao lưu hàng tuần hoặc trước thay đổi lớn. Không ghi connection string thật vào file hoặc chat.

```bash
pg_dump "<NEON_CONNECTION_STRING>" > backup_hangulflow_$(date +%F).sql
```

Khôi phục chỉ thực hiện sau khi xác nhận đúng file backup:

```bash
psql "<NEON_CONNECTION_STRING>" < backup_hangulflow_YYYY-MM-DD.sql
```

Neon cũng có point-in-time recovery trong Dashboard. Khi có sự cố dữ liệu, ưu tiên khôi phục point-in-time trước khi import thủ công.

---

## 10. Xử lý lỗi thường gặp

| Lỗi | Kiểm tra | Cách xử lý |
|---|---|---|
| Health timeout lần đầu | Render đang sleep | Chờ 30–90 giây rồi thử lại |
| CORS blocked | `CORS_ORIGINS` | Đặt đúng domain Vercel, có `https://`, không có `/` cuối |
| Cookie không lưu | `SECURE_COOKIES` và HTTPS | Đặt `SECURE_COOKIES=true`, mở frontend bằng HTTPS |
| `users does not exist` | Migration | Chạy `python -m alembic upgrade head` |
| SSL connection closed | Pool/database | Bản hiện tại đã có `pool_pre_ping` và `pool_recycle=300`; xem Render Logs |
| Gemini 429 | Hết quota | Chờ quota hồi phục; quiz/kế hoạch tự fallback |
| Gemini 400/403 | Key/model/quyền | Kiểm tra `GEMINI_API_KEY`, `GEMINI_MODEL` trên Render |
| Không tạo được admin | Sai thư mục hoặc DB URL | Chạy CLI trong backend trên Render, kiểm tra `DATABASE_URL` |
| Frontend gọi sai backend | `VITE_API_BASE` | Đặt đúng `https://hangul-flow.onrender.com`, redeploy Vercel |

---

## 11. Quy trình cập nhật code

Tại thư mục dự án:

```powershell
git status
git pull origin main
```

Sau khi sửa:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm run build
cd ..
git diff --check
git add <cac-file-da-sua>
git commit -m "Mo ta ngan gon thay doi"
git push origin main
```

Không commit các file sau:

- `backend/.env`
- `*.db`
- `node_modules/`
- `.venv/`
- API key, password, connection string thật

---

## 12. Chi phí và giới hạn

- Render Free: backend có thể ngủ khi idle; request đầu sau khi ngủ có độ trễ.
- Neon Free: giới hạn storage/compute theo chính sách hiện hành của Neon.
- Vercel Hobby: phù hợp dự án cá nhân/phi thương mại theo điều khoản Vercel.
- Gemini: dùng model `gemini-3.5-flash-lite`; khi hết quota, quiz và daily plan fallback không AI.
- Luôn kiểm tra bảng giá và điều khoản chính thức trước khi thay đổi gói.

---

## 13. Thông tin cần ghi lại sau khi hoàn tất frontend

Điền các giá trị này bằng thông tin thật do dịch vụ cấp:

```text
FRONTEND_URL=https://<domain-vercel-that>
BACKEND_URL=https://hangul-flow.onrender.com
GITHUB_REPOSITORY=https://github.com/hungxuoi24-del/hangul_flow
RENDER_SERVICE=hangul_flow
NEON_PROJECT=polished-heart-19820987
```

Không ghi `DATABASE_URL`, `GEMINI_API_KEY` hoặc mật khẩu vào file này.
