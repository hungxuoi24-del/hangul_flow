# IMPLEMENTATION PLAN — HANGUL FLOW Full System Upgrade

> Ngày tạo: 2026-12-25. Cập nhật tiến độ trực tiếp trong file này.

## 1. Trạng thái đã có (đã kiểm thử / production)

| Hạng mục | Trạng thái |
|---|---|
| Auth (đăng nhập, khóa tài khoản, phân quyền, cookie cross-site) | Hoàn tất — 81/81 test, production OK |
| OCR sách/vở qua Gemini (`/ai/extract-lesson`), draft → xác nhận | Hoàn tất, đã kiểm thật bằng key |
| Quiz generator (fallback) + quiz AI theo bài | Hoàn tất |
| Kế hoạch hằng ngày AI + fallback | Hoàn tất |
| Giải thích câu sai AI | Hoàn tất, đã kiểm thật |
| SRS (SM-2), luyện viết/recall tự đánh giá, luyện nghe TTS chọn nghĩa | Hoàn tất |
| Responsive cơ bản (nav mobile, bottom bar) | Có |
| Deploy: Vercel + Render + Neon | Online |

## 2. Lỗi / thiếu sót chính so với mục tiêu (DEEP EXPLAIN)

1. **Không có quy trình học bắt buộc theo thứ tự.** Nhiệm vụ hiện tại là danh sách
   tự do (task), người học có thể bỏ bước, không có trạng thái phiên học lưu ở
   backend → không khôi phục tiến độ sau khi tải lại trang/đổi thiết bị.
   - Nguyên nhân gốc: chỉ có `Task` (pending/done), không có entity "phiên học
     hôm nay" giữ `current_step` và kết quả từng bước.
   - Module cần sửa: backend `models.py` (thêm `StudySession`), router mới
     `study.py`, migration Alembic; frontend trang "Buổi học hôm nay".

2. **Trắc nghiệm không cố định 25 câu theo toàn bộ kiến thức đã học.** Quiz hiện
   tại theo bài học (10 câu) hoặc review (10). Không có chế độ 25 câu tình huống.
   - Module: `quiz_generator.py` (thêm sinh câu tình huống), router `study.py`.

3. **Luyện viết chỉ là tự viết ra vở + tự đánh giá**, không có 20 câu mixed
   (điền từ/điền ngữ pháp/hoàn thành câu/sắp xếp từ/viết câu/sửa lỗi) và không
   chấm tự động phân loại lỗi.
   - Module: service mới `writing_generator.py` + chấm; router `study.py`.

4. **Chưa có "chụp vở đối chiếu"**: đối chiếu ảnh chữ viết với danh mục từ được
   giao, trả đúng/sai/không đọc được, phân biệt lỗi OCR với lỗi người học.
   - Module: `ai_service.py` (prompt mới), router `ai.py` endpoint
     `POST /ai/check-notebook`.

5. **Chưa có bàn phím Hangul ảo** (ghép âm tiết đúng) cho desktop/mobile.
   - Module: `frontend/src/components/HangulKeyboard.tsx` + util ghép jamo.

6. **Luyện nghe chỉ có từ đơn**, chưa có hội thoại theo trình độ; câu hỏi chưa
   gắn chặt với nội dung audio (hiện tại dùng cùng dữ liệu từ vựng — chấp nhận
   được cho fallback, cần thêm hội thoại AI khi có key).
   - Module: `quiz_generator.py`/`ai_service.py` (dialogue), `ListeningTrainer`.

7. **Báo cáo tổng kết & bài tập về nhà cá nhân hóa theo phiên** chưa có: tiến độ
   hiện tại chỉ tổng hợp luyện tập, chưa tổng hợp kết quả từng bước phiên học.
   - Module: router `study.py` (`/report`), tái sử dụng SRS + `task_generator`.

8. **Responsive**: đã có cấu trúc mobile-first; cần rà lại các màn hình mới ở
   viewport 320–1440 khi tích hợp.

## 3. Thứ tự triển khai

1. **Backend — StudySession** (model + migration + router + test): phiên học
   hôm nay, 7 bước bắt buộc, khóa bước, lưu kết quả JSON, khôi phục tiến độ.
2. **Backend — writing_generator** (20 câu, 6 dạng, chấm + phân loại lỗi) + test.
3. **Backend — check-notebook** (Gemini đối chiếu chữ viết, fallback báo lỗi)
   + test.
4. **Backend — quiz 25 câu tình huống** (generator + AI khi có key) + test.
5. **Backend — report + homework** (tổng hợp phiên + SRS → bài tập về nhà) + test.
6. **Frontend — HangulKeyboard** + util jamo.
7. **Frontend — trang "Buổi học hôm nay"** dẫn bước, khôi phục tiến độ, dùng
   bàn phím Hangul cho các ô nhập tiếng Hàn.
8. **Frontend — luyện nghe hội thoại** (AI, fallback câu từ).
9. **Responsive audit** các màn hình mới (320→1440).
10. **Kiểm thử toàn bộ + build + push + xác minh production.**

## 4. Phụ thuộc & rủi ro

- Gemini key: đã cấu hình production (`ai_enabled: true`). Mọi tính năng AI
  phải có fallback không AI khi hết quota — không chặn quy trình học.
- Không xóa/sửa bảng hiện có: chỉ **thêm** bảng `study_sessions`. Migration
  an toàn, không mất dữ liệu.
- TTS dùng Web Speech API (đã dùng); hội thoại AI chỉ là nội dung text đọc qua
  TTS — không tạo file audio, tránh lưu trữ trên Render free.
- 25/20 câu với bài học ít nội dung: generator phải tự mở rộng bằng pool mẫu
  (đã có `EXTRA_VOCAB_POOL`) và tránh trùng lặp; nếu vẫn thiếu, giới hạn số câu
  thực tế và ghi rõ trong phản hồi.

## 5. Test cần bổ sung

- StudySession: tạo/lấy phiên hôm nay, không nhảy bước, hoàn thành tuần tự,
  khôi phục trạng thái, phân tách user A/B.
- Writing generator: đủ 20 câu, chấm đúng/sai chấp nhận biến thể, phân loại lỗi.
- Check-notebook: không key → lỗi thân thiện; có key (mock) → đúng/sai/không đọc được.
- Quiz 25: đủ câu, không trùng, đáp án nằm trong options.
- Report/homework: tổng hợp đúng số liệu, tạo nhiệm vụ ngày mai.
- Frontend: build TS pass; HangulKeyboard ghép âm tiết đúng (unit-ish qua util).

## 6. Tiến độ

- [x] Audit + plan
- [x] StudySession backend (models + migration c9d2e4a5b6f7 + router study.py + 11 test — 92/92 pass)
- [x] Writing generator (20 câu, 6 dạng, chấm + phân loại lỗi)
- [x] Check-notebook (backend)
- [x] Quiz 25 câu tình huống (sinh đủ 25 bằng vòng lặp xoay dạng)
- [x] Report + homework (backend)
- [x] Hangul keyboard (bàn phím ảo ghép âm tiết, 37 test pass)
- [x] Trang Buổi học hôm nay (/buoi-hoc, khôi phục tiến độ, chặn nhảy bước)
- [x] Luyện nghe (Web Speech API ko-KR phát thật, đề lưu trong phiên)
- [ ] Responsive audit
- [ ] Full test + deploy + verify
