# Hướng dẫn triển khai HANGUL FLOW (production, 7–8 người dùng)

Kiến trúc triển khai khuyến nghị:

| Thành phần | Dịch vụ | Gói miễn phí có đủ? |
|---|---|---|
| Backend FastAPI | [Render](https://render.com) (Web Service) | Đủ cho 7–8 người (ngủ sau 15 phút không hoạt động — người đầu tiên chờ ~30 giây khi mở lại) |
| Database PostgreSQL | [Neon](https://neon.tech) | Free tier 0.5 GB — đủ rất lâu cho 7–8 người học từ vựng |
| Frontend React/Vite | [Vercel](https://vercel.com) | Đủ hoàn toàn |

Chi phí: **0 đồng/tháng** ở mức này. Các giới hạn cụ thể xem mục 10.

---

## 1. Chuẩn bị GitHub

1. Tạo repository trên GitHub (ví dụ `hangul-flow`).
2. Đẩy mã nguồn:
   ```powershell
   cd "d:\HANGUL FLOW"
   # Cài git nếu chưa có: winget install -e --id Git.Git
   git init
   git add .
   git commit -m "HANGUL FLOW: nhiều người dùng + xác thực + deploy"
   git remote add origin https://github.com/<tai-khoan>/hangul-flow.git
   git push -u origin main
   ```
3. Kiểm tra `.gitignore` đã loại trừ `.env`, `*.db`, `node_modules`, `.venv` — **không bao giờ commit khóa API hay mật khẩu**.

## 2. Tạo PostgreSQL trên Neon

1. Đăng ký Neon → tạo Project mới (chọn region gần người dùng nhất, ví dụ Singapore).
2. Mở Dashboard → **Connection String** (pooled connection), dạng:
   `postgresql://user:pass@ep-xxx-pooler.region.aws.neon.tech/neondb?sslmode=require`
3. Lưu chuỗi này — dùng ở bước cấu hình backend. **Không chia sẻ công khai.**

## 3. Cấu hình biến môi trường backend (trên Render)

Tạo Web Service mới từ repo GitHub:

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment variables:**

| Biến | Giá trị |
|---|---|
| `DATABASE_URL` | chuỗi kết nối Neon ở bước 2 |
| `GEMINI_API_KEY` | khóa Gemini API (miễn phí tại https://aistudio.google.com/apikey — để trống thì quiz/kế hoạch dùng phương án không AI) |
| `CORS_ORIGINS` | `https://<tên-domain-vercel-của-bạn>` |
| `SECURE_COOKIES` | `true` |

Render cấp HTTPS tự động. `SECURE_COOKIES=true` bắt buộc để cookie phiên có cờ `Secure`.

## 4. Deploy backend

1. Nhấn **Deploy** trên Render — chờ build xong (~2–3 phút lần đầu).
2. Kiểm tra: mở `https://<backend-url>/api/v1/health` → phải trả `{"status": "ok", ...}`.

## 5. Deploy frontend lên Vercel

1. Đăng ký Vercel bằng GitHub → **Add New Project** → chọn repo.
2. Cấu hình:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Vite (tự nhận)
   - **Build Command:** `npm run build`
   - **Environment variable:** `VITE_API_BASE = https://<backend-url-render>` (không có `/` ở cuối)
3. Deploy → nhận domain `https://<tên>.vercel.app`.
4. **Quay lại Render** cập nhật `CORS_ORIGINS` đúng domain Vercel vừa nhận → backend tự redeploy.

## 6. Chạy migration trên database production

Từ máy cá nhân (database Neon cho phép kết nối từ xa):

```powershell
cd backend
# Tạo venv nếu chưa có, cài requirements
$env:DATABASE_URL = "postgresql://user:pass@ep-xxx-pooler...neon.tech/neondb?sslmode=require"
d:\HANGUL FLOW\.venv\Scripts\python.exe -m alembic upgrade head
```

Hoặc dùng **Render Shell** (tab Shell của Web Service) để chạy trực tiếp trên nền tảng:
```bash
cd backend && python -m alembic upgrade head
```

Xác nhận: bảng `users` tồn tại trong Neon Dashboard → Tables.

## 7. Tạo tài khoản quản trị đầu tiên — AN TOÀN

**Không có mật khẩu mặc định trong code.** Mật khẩu admin được nhập ẩn khi chạy lệnh.

Cách khuyến nghị — dùng Render Shell (mật khẩu không đi qua biến môi trường shell):

1. Mở Web Service trên Render → tab **Shell**.
2. Chạy:
   ```bash
   cd /opt/render/project/src/backend   # hoặc đường dẫn repo trên Render
   python -m app.cli create-admin <ten-dang-nhap>
   ```
3. Nhập mật khẩu hai lần khi được hỏi (không hiện ký tự).

Cách thay thế từ máy cá nhân (chỉ chạy khi database production cho phép kết nối ngoài):
```powershell
$env:DATABASE_URL = "<chuỗi Neon>"
python -m app.cli create-admin <ten-dang-nhap>
```

4. Đăng nhập lần đầu bằng tài khoản admin → vào **Cài đặt → Quản trị tài khoản → Tạo tài khoản** để tạo 7–8 tài khoản người học. Ghi mật khẩu và trao cho từng người một cách an toàn (trò chuyện riêng, không gửi nhóm).
5. Người dùng nên đổi mật khẩu ngay lần đăng nhập đầu (trang **Tài khoản**).

## 8. Kiểm tra sau khi deploy — checklist bắt buộc

- [ ] `https://<backend>/api/v1/health` trả ok
- [ ] Đăng nhập sai → thông báo tiếng Việt, không lộ chi tiết
- [ ] Sai mật khẩu 5 lần → tài khoản tạm khóa 15 phút
- [ ] Đăng nhập admin → thấy mục "Quản trị tài khoản"
- [ ] Tạo 2 tài khoản thử nghiệm A và B
- [ ] A tạo bài học + luyện tập → B đăng nhập **không thấy** dữ liệu của A (kiểm cả trường hợp sửa ID trên URL)
- [ ] Tạo bài học → xác nhận → nhiệm vụ xuất hiện
- [ ] Làm quiz → luyện viết → trang Ôn tập có nội dung
- [ ] Tải lại trang → dữ liệu không mất
- [ ] Đổi mật khẩu → đăng nhập lại bằng mật khẩu mới được
- [ ] Đăng xuất → quay lại trang đăng nhập, không xem được nội dung cũ
- [ ] Trên điện thoại: đăng nhập, làm quiz, luyện viết hoạt động tốt

## 9. Sao lưu, khôi phục và xử lý lỗi phổ biến

**Sao lưu (khuyến nghị hàng tuần hoặc trước thay đổi lớn):**
```bash
# Dùng pg_dump từ máy cá nhân với chuỗi Neon (thay placeholders)
pg_dump "postgresql://user:pass@ep-xxx-pooler...neon.tech/neondb?sslmode=require" > backup_hangulflow_$(date +%F).sql
```
Neon cũng lưu point-in-time recovery ở free tier — có thể khôi phục về thời điểm bất kỳ trong 7 ngày qua qua Dashboard → Restore.

**Khôi phục:**
```bash
psql "postgresql://...neondb?sslmode=require" < backup_hangulflow_YYYY-MM-DD.sql
```

**Lỗi thường gặp:**

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `CORS` lỗi trong console trình duyệt | `CORS_ORIGINS` chưa đúng domain Vercel | Cập nhật biến trên Render, gồm scheme `https://`, không có `/` cuối |
| Cookie không lưu, đăng nhập bị văng | Chưa bật `SECURE_COOKIES=true` hoặc truy cập HTTP | Bật biến, dùng URL HTTPS |
| Backend ngủ, mở web chờ lâu | Free Render ngủ sau 15 phút | Bình thường — request đầu đánh thức (~30 giây); có thể dùng cron-ping nếu khó chịu |
| `relation "users" does not exist` | Chưa chạy migration | Chạy `alembic upgrade head` với `DATABASE_URL` production |
| Migration lỗi `ALTER` trên SQLite | Chỉ gặp cục bộ — production PostgreSQL hỗ trợ ALTER đầy đủ | Không cần xử lý |

## 10. Chi phí và giới hạn cần chú ý

- **Render free:** 750 giờ/tháng — đủ 1 service chạy thường xuyên; ngủ sau 15 phút idle; 512 MB RAM. Nếu không chấp nhận độ trễ đánh thức, gói Starter $7/tháng luôn thức.
- **Neon free:** 0.5 GB lưu trữ, 190 giờ compute/tháng — 7–8 người học từ vựng tiêu tốn rất ít (ước tính < 10 MB/năm). Vượt giới hạn compute sẽ tạm ngừng đến chu kỳ sau.
- **Vercel free (Hobby):** dư tải cho một trang học tập cá nhân. Lưu ý: Hobby dành cho dự án phi thương mại.
- **Gemini API (tùy chọn):** hạn mức miễn phí của gemini-2.5-flash đủ cho 7–8 người học (vài chục request/ngày). Hết quota → quiz/kế hoạch tự chuyển sang phương án không AI; chức năng giải thích AI và nhận diện ảnh sẽ báo tạm không khả dụng. Không cấu hình khóa thì mọi thứ khác hoạt động bình thường.
