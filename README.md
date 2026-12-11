# HANGUL FLOW — Gia sư tiếng Hàn cá nhân

Ứng dụng web học tiếng Hàn dành cho người Việt mới bắt đầu (hướng đến TOPIK I / TOPIK 2).
Biến bài học trên lớp thành lộ trình luyện tập hằng ngày: chụp ảnh trang sách, kiểm tra
nội dung nhận diện, nhận nhiệm vụ cá nhân hóa, luyện viết vào vở, làm quiz theo tình huống,
và ôn tập theo lịch cách quáng (SM-2).

**Toàn bộ giao diện sử dụng tiếng Việt.** Tiếng Hàn chỉ xuất hiện trong nội dung phục vụ việc học.
**Hỗ trợ nhiều người dùng:** tài khoản riêng do quản trị cấp, dữ liệu hoàn toàn tách biệt,
mật khẩu băm scrypt, phiên đăng nhập cookie HttpOnly. Hướng dẫn triển khai online: [DEPLOYMENT.md](DEPLOYMENT.md).

---

## Kiến trúc

```
HANGUL FLOW/
├── backend/                 # FastAPI + SQLAlchemy + Alembic
│   ├── app/
│   │   ├── main.py          # Điểm vào FastAPI, CORS, xử lý lỗi tiếng Việt
│   │   ├── config.py        # Cấu hình từ biến môi trường (.env)
│   │   ├── database.py      # Engine, session
│   │   ├── models.py        # 7 bảng: lessons, vocabularies, grammar_points,
│   │   │                    #   tasks, practice_logs, review_schedule, settings
│   │   ├── schemas.py       # Pydantic — xác thực dữ liệu vào/ra
│   │   ├── srs.py           # Thuật toán ôn tập cách quáng (biến thể SM-2)
│   │   ├── routers/         # lessons, vocabularies, grammar, tasks, practice,
│   │   │                    #   quiz, review, progress, settings, ai
│   │   └── services/
│   │       ├── ai_service.py       # Gemini AI: OCR, tạo quiz, kế hoạch hằng ngày, giải thích (tùy chọn)
│   │       ├── task_generator.py   # Sinh nhiệm vụ theo nội dung + mục tiêu thời gian
│   │       └── quiz_generator.py   # Sinh câu hỏi từ nội dung đã xác nhận
│   ├── alembic/             # Migration database
│   ├── tests/               # 37 bài kiểm thử (pytest)
│   └── .env.example         # Biến môi trường mẫu
└── frontend/                # React 19 + TypeScript + Vite + Tailwind CSS 4
    └── src/
        ├── components/      # Design system (ui.tsx), Layout, QuizRunner,
        │                    #   HandwritingTrainer, ListeningTrainer
        ├── pages/           # Tổng quan, Bài học, Từ vựng, Ngữ pháp,
        │                    #   Phòng luyện tập, Ôn tập, Tiến độ, Cài đặt
        └── lib/             # API client, tiện ích (phát âm, định dạng ngày)
```

## Yêu cầu

- Python 3.12+
- Node.js 18+ (đã thử với Node 26)
- Không bắt buộc khóa AI — ứng dụng dùng được đầy đủ khi không có

## Chạy dự án (local)

### 0. Tạo tài khoản admin đầu tiên

```powershell
cd backend
d:\HANGUL FLOW\.venv\Scripts\python.exe scripts\create_initial_admin.py
# hoặc đặt mật khẩu qua biến môi trường HF_ADMIN_PASS trước khi chạy
```

Sau khi chạy ứng dụng, đăng nhập bằng tài khoản admin rồi vào **Cài đặt → Quản trị tài khoản** để tạo tài khoản cho từng người học. Có thể tạo thêm qua CLI:

```powershell
.venv\Scripts\python.exe -m app.cli create-user <ten-dang-nhap>
.venv\Scripts\python.exe -m app.cli list-users
.venv\Scripts\python.exe -m app.cli reset-password <ten-dang-nhap>
```

### 1. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# (Khuyến nghị) tạo tệp .env từ mẫu
Copy-Item .env.example .env

# Tạo bảng bằng migration
.venv\Scripts\python -m alembic upgrade head

# Chạy máy chủ
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

API và tài liệu tương tác: http://127.0.0.1:8000/docs

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173 — Vite tự chuyển tiếp `/api` về backend cổng 8000.

### 3. Chạy kiểm thử

```powershell
cd backend
.venv\Scripts\python -m pytest tests
```

71 bài kiểm thử bao gồm: tạo/xác nhận bài học, CRUD từ vựng và ngữ pháp,
sinh nhiệm vụ, quiz, luyện tập → cập nhật SRS, ôn tập, tiến độ, cài đặt,
giới hạn ảnh AI (định dạng, dung lượng), bền vững dữ liệu, **đăng nhập hợp lệ/sai,
khóa tài khoản sau 5 lần sai, tách biệt dữ liệu giữa hai tài khoản A/B,
chặn truy cập chéo qua ID, endpoint bắt buộc đăng nhập**.

```powershell
cd frontend
npm run build     # kiểm tra TypeScript + đóng gói production
```

## Tính năng chính

### Luồng học hằng ngày
1. **Tải bài học mới** — chụp/kéo thả ảnh trang sách, hoặc nhập thủ công.
2. **Kiểm tra nội dung** — AI trích xuất từ vựng + ngữ pháp thành bản nháp;
   người dùng sửa, xóa mục sai, xem phần AI không chắc chắn.
3. **Xác nhận** — chỉ nội dung đã xác nhận mới được lưu và sinh nhiệm vụ.
4. **Nhiệm vụ hôm nay** — sinh tự động, ưu tiên ôn nội dung cũ khi nhiều nội dung đến hạn,
   cắt khối lượng theo mục tiêu thời gian (Cài đặt).
5. **Phòng luyện tập** — quiz trắc nghiệm/điền khuyết/nghe; luyện viết vào vở
   (gợi ý → tự viết → mở đáp án → tự đánh giá 4 mức nhớ).
6. **Ôn tập** — lịch SM-2: đúng → giãn cách tăng (1 → 6 → 13… ngày), sai → quay lại sau 1 ngày.
7. **Tiến độ** — độ chính xác theo kỹ năng, biểu đồ 7 ngày, điểm yếu (sai ≥ 2 lần).
   Chỉ số không đủ dữ liệu sẽ ẩn, không hiển thị số giả.

### AI (Google Gemini) — điều kiện dùng
- Đặt `GEMINI_API_KEY` trong `backend/.env` để bật (lấy miễn phí tại https://aistudio.google.com/apikey).
- Bốn chức năng: nhận diện ảnh bài học, tạo quiz từ bài đã xác nhận, kế hoạch học hằng ngày
  cá nhân hóa, giải thích câu sai bằng tiếng Việt.
- Ảnh được gửi đến Gemini API để trích xuất (người dùng được thông báo trước khi gửi).
- Quiz và kế hoạch hằng ngày có phương án dự phòng không AI khi thiếu khóa/hết quota.
- **Không có khóa**: `/api/v1/ai/status` trả về `{ai_enabled: false}`; giao diện tự chuyển
  sang nhập thủ công kèm thông báo rõ ràng. Không có dữ liệu mẫu giả.
- Kết quả AI luôn ở tầng nháp — không tự biến nội dung nhận diện sai thành kiến thức chính thức.
- Giới hạn: tối đa 5 ảnh/lần, mỗi ảnh ≤ 5 MB, định dạng PNG/JPEG/WebP/GIF.

### Phát âm
Dùng Web Speech API của trình duyệt (ko cần dịch vụ ngoài). Nếu trình duyệt không hỗ trợ,
các nút nghe bị ẩn/vô hiệu và phần còn lại hoạt động bình thường.

## Bảo mật
- **Tài khoản riêng cho từng người** — admin tạo, khóa, mở khóa, đặt lại mật khẩu.
- Mật khẩu băm bằng **scrypt** (salt ngẫu nhiên); không lưu dạng văn bản, không có mật khẩu mặc định trong code.
- Phiên đăng nhập bằng cookie **HttpOnly + SameSite=Lax + Secure** (production); database chỉ lưu SHA-256 của token.
- Sai mật khẩu 5 lần liên tiếp → tạm khóa 15 phút (chống dò mật khẩu).
- Mọi truy vấn dữ liệu lọc theo `user_id` từ phiên đăng nhập — ID của người khác trả về 404.
- Không cho gắn dữ liệu chéo tài khoản qua `lesson_id`.
- Khóa API AI chỉ nằm ở backend (.env), không bao giờ gửi xuống frontend.
- Kiểm tra định dạng + dung lượng ảnh ở backend trước khi xử lý.
- Lỗi API trả thông báo tiếng Việt chung, không lộ stack trace.
- Xóa dữ liệu chỉ giới hạn trong tài khoản hiện tại.
- CORS giới hạn theo nguồn gốc cấu hình.

## Giới hạn đã biết
- Không có đăng ký công khai — tài khoản do quản trị cấp (đúng thiết kế cho nhóm nhỏ).
- Lịch ôn tính theo ngày (không theo giờ) — phù hợp học hằng ngày.
- Nhận dạng giọng nói (luyện nói) chưa tích hợp — cần dịch vụ chuyên dụng.
- OCR dựa hoàn toàn vào mô hình thị giác của Gemini; ảnh mờ có thể nhận diện sai,
  vì vậy bắt buộc có bước người dùng kiểm tra trước khi lưu.
- Thử nghiệm cục bộ dùng SQLite; production nên dùng PostgreSQL (hướng dẫn trong DEPLOYMENT.md).

## API

Tài liệu tự sinh: `http://127.0.0.1:8000/docs` (Swagger UI).

Nhóm chính: `/api/v1/lessons`, `/api/v1/vocabularies`, `/api/v1/grammar`,
`/api/v1/tasks`, `/api/v1/practice`, `/api/v1/quiz`, `/api/v1/review`,
`/api/v1/progress`, `/api/v1/settings`, `/api/v1/ai`.
