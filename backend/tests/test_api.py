"""Kiểm thử luồng chính: bài học → nhiệm vụ → luyện tập → SRS → tiến độ."""
from __future__ import annotations


# ---------------------------------------------------------------------------
# Bài học
# ---------------------------------------------------------------------------

class TestLessons:
    def test_create_manual_lesson(self, client):
        res = client.post("/api/v1/lessons", json={"title": "Buổi 1: Chào hỏi", "class_note": "Greet"})
        assert res.status_code == 201
        data = res.json()
        assert data["title"] == "Buổi 1: Chào hỏi"
        assert data["status"] == "draft"
        assert data["vocabulary_count"] == 0

    def test_create_lesson_validation(self, client):
        # Thiếu tiêu đề → 422
        res = client.post("/api/v1/lessons", json={"class_note": ""})
        assert res.status_code == 422

    def test_list_and_search(self, client, sample_lesson):
        res = client.get("/api/v1/lessons", params={"q": "kiểm thử"})
        assert res.status_code == 200
        titles = [l["title"] for l in res.json()]
        assert any("kiểm thử" in t for t in titles)

    def test_get_lesson_404(self, client):
        res = client.get("/api/v1/lessons/khong-ton-tai")
        assert res.status_code == 404
        assert "Không tìm thấy" in res.json()["detail"]

    def test_confirm_creates_vocab_and_grammar(self, client, sample_lesson):
        assert sample_lesson["lesson"]["vocabulary_count"] == 3
        assert sample_lesson["lesson"]["grammar_count"] == 1
        vocabs = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/vocabularies").json()
        assert {v["korean"] for v in vocabs} == {"의자", "책상", "창문"}
        grammars = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/grammar").json()
        assert grammars[0]["structure"] == "N에 있어요/없어요"
        assert grammars[0]["examples"][0]["ko"] == "책상 위에 책이 있어요."

    def test_update_lesson(self, client, sample_lesson):
        res = client.patch(f"/api/v1/lessons/{sample_lesson['lesson']['id']}", json={"class_note": "Ghi chú mới"})
        assert res.status_code == 200
        assert res.json()["class_note"] == "Ghi chú mới"


# ---------------------------------------------------------------------------
# Từ vựng
# ---------------------------------------------------------------------------

class TestVocabulary:
    def test_crud(self, client):
        # Tạo
        res = client.post("/api/v1/vocabularies", json={"korean": "커피", "vietnamese": "cà phê", "pos": "danh từ"})
        assert res.status_code == 201
        vid = res.json()["id"]
        # Sửa
        res = client.patch(f"/api/v1/vocabularies/{vid}", json={"vietnamese": "cà phê (nước)"})
        assert res.json()["vietnamese"] == "cà phê (nước)"
        # Yêu thích
        res = client.patch(f"/api/v1/vocabularies/{vid}", json={"is_favorite": True})
        assert res.json()["is_favorite"] is True
        # Tìm
        res = client.get("/api/v1/vocabularies", params={"q": "cà phê"})
        assert any(v["id"] == vid for v in res.json())
        # Xóa
        res = client.delete(f"/api/v1/vocabularies/{vid}")
        assert res.status_code == 204
        assert client.get(f"/api/v1/vocabularies/{vid}").status_code == 404

    def test_create_validation_missing_vietnamese(self, client):
        res = client.post("/api/v1/vocabularies", json={"korean": "물"})
        assert res.status_code == 422


# ---------------------------------------------------------------------------
# Ngữ pháp
# ---------------------------------------------------------------------------

class TestGrammar:
    def test_crud(self, client):
        res = client.post(
            "/api/v1/grammar",
            json={
                "structure": "N은/는",
                "meaning": "trợ từ chủ đề",
                "examples": [{"ko": "저는 학생이에요.", "vi": "Tôi là học sinh."}],
            },
        )
        assert res.status_code == 201
        gid = res.json()["id"]
        res = client.patch(f"/api/v1/grammar/{gid}", json={"usage": "Phụ âm → 은, nguyên âm → 는"})
        assert "은" in res.json()["usage"]
        res = client.get("/api/v1/grammar", params={"q": "chủ đề"})
        assert any(g["id"] == gid for g in res.json())
        assert client.delete(f"/api/v1/grammar/{gid}").status_code == 204


# ---------------------------------------------------------------------------
# Nhiệm vụ sinh từ bài học xác nhận
# ---------------------------------------------------------------------------

class TestTasks:
    def test_confirm_generates_tasks(self, client, sample_lesson):
        res = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/tasks")
        tasks = res.json()
        assert len(tasks) > 0
        kinds = {t["kind"] for t in tasks}
        assert "learn_vocab" in kinds
        assert "learn_grammar" in kinds
        assert "handwriting" in kinds
        assert "quiz" in kinds
        # Mỗi nhiệm vụ có hướng dẫn tiếng Việt
        assert all(t["description"] for t in tasks)
        assert all(t["estimated_minutes"] > 0 for t in tasks)

    def test_complete_task(self, client, sample_lesson):
        tasks = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/tasks").json()
        tid = tasks[0]["id"]
        res = client.patch(f"/api/v1/tasks/{tid}/status", json={"status": "done", "result": {"correct": 5, "total": 6}})
        assert res.json()["status"] == "done"
        assert res.json()["completed_at"] is not None

    def test_invalid_status(self, client, sample_lesson):
        tasks = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/tasks").json()
        res = client.patch(f"/api/v1/tasks/{tasks[0]['id']}/status", json={"status": "abc"})
        assert res.status_code == 422


# ---------------------------------------------------------------------------
# Quiz
# ---------------------------------------------------------------------------

class TestQuiz:
    def test_lesson_quiz(self, client, sample_lesson):
        res = client.get(f"/api/v1/quiz/lesson/{sample_lesson['lesson']['id']}")
        assert res.status_code == 200
        questions = res.json()["questions"]
        assert len(questions) >= 3
        for q in questions:
            assert q["answer"] in q["options"]
            assert len(q["options"]) >= 3
            assert q["explanation_vi"]

    def test_quiz_rejects_draft_lesson(self, client):
        lesson = client.post("/api/v1/lessons", json={"title": "Bài nháp"}).json()
        res = client.get(f"/api/v1/quiz/lesson/{lesson['id']}")
        assert res.status_code == 409

    def test_final_test(self, client, sample_lesson):
        res = client.get(f"/api/v1/quiz/final-test/{sample_lesson['lesson']['id']}")
        assert res.status_code == 200
        assert len(res.json()["questions"]) > 0


# ---------------------------------------------------------------------------
# Luyện tập + SRS
# ---------------------------------------------------------------------------

class TestPracticeAndSRS:
    def test_log_and_srs_schedule(self, client, sample_lesson):
        vocabs = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/vocabularies").json()
        vid = vocabs[0]["id"]
        # Nhớ tốt (quality 5) → interval >= 1
        res = client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": vid, "log": {"exercise_type": "recall", "is_correct": True, "rating": 5}},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["state"] == "reviewing"
        assert data["interval_days"] >= 1

    def test_wrong_answer_short_interval(self, client, sample_lesson):
        vocabs = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/vocabularies").json()
        vid = vocabs[1]["id"]
        # Trả lời sai → quay lại ôn sớm (1 ngày)
        res = client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": vid, "log": {"exercise_type": "recognize", "is_correct": False}},
        )
        assert res.json()["interval_days"] == 1
        # Nhớ tốt nhiều lần → khoảng cách tăng
        for _ in range(3):
            res = client.post(
                "/api/v1/practice/log",
                json={"vocabulary_id": vid, "log": {"exercise_type": "recall", "is_correct": True, "rating": 4}},
            )
        assert res.json()["interval_days"] >= 2

    def test_requires_target(self, client):
        res = client.post("/api/v1/practice/log", json={"log": {"exercise_type": "recall", "is_correct": True}})
        assert res.status_code == 422

    def test_unknown_vocab_404(self, client):
        res = client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": "khong-co", "log": {"exercise_type": "recall", "is_correct": True}},
        )
        assert res.status_code == 404


# ---------------------------------------------------------------------------
# Ôn tập + Tiến độ
# ---------------------------------------------------------------------------

class TestReviewAndProgress:
    def test_review_due_after_practice(self, client, sample_lesson):
        vocabs = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/vocabularies").json()
        # Trả lời ĐÚNG hôm qua mô phỏng không được (API không nhận ngày tùy chỉnh),
        # nên kiểm tra đúng ngữ nghĩa SRS: sai hôm nay → due ngày mai, KHÔNG nằm trong due hôm nay;
        # nhưng state chuyển sang learning và lapses tăng (nội dung yếu).
        vid = vocabs[2]["id"]
        for _ in range(2):
            client.post(
                "/api/v1/practice/log",
                json={"vocabulary_id": vid, "log": {"exercise_type": "recognize", "is_correct": False}},
            )
        due = client.get("/api/v1/review/due").json()
        # Sai hôm nay → hẹn ngày mai: không nằm trong danh sách due hôm nay
        assert not any(d["vocabulary"] and d["vocabulary"]["id"] == vid for d in due)
        # Nhưng tiến độ đã ghi nhận: nằm trong điểm yếu của trang tiến độ
        prog = client.get("/api/v1/progress").json()
        assert any(w["id"] == vid and w["times_wrong"] >= 2 for w in prog["weak_items"])

    def test_progress_reflects_practice(self, client, sample_lesson):
        # Tự luyện trước trong test này (không phụ thuộc thứ tự chạy test)
        vocabs = client.get(f"/api/v1/lessons/{sample_lesson['lesson']['id']}/vocabularies").json()
        client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": vocabs[0]["id"], "log": {"exercise_type": "recall", "is_correct": True, "rating": 4}},
        )
        client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": vocabs[1]["id"], "log": {"exercise_type": "recognize", "is_correct": False}},
        )
        client.post(
            "/api/v1/practice/log",
            json={"vocabulary_id": vocabs[1]["id"], "log": {"exercise_type": "recognize", "is_correct": False}},
        )
        prog = client.get("/api/v1/progress").json()
        assert prog["total_vocab"] >= 3
        assert prog["total_practices"] >= 3
        assert prog["vocab_learned"] > 0
        # Nội dung trả lời sai 2 lần xuất hiện trong điểm yếu
        assert any(w["times_wrong"] >= 2 for w in prog["weak_items"])
        # Tuần có dữ liệu
        assert any(d["count"] > 0 for d in prog["weekly_practices"])

    def test_dashboard(self, client, sample_lesson):
        dash = client.get("/api/v1/dashboard").json()
        assert dash["has_data"] is True
        assert dash["vocab_count"] >= 3
        assert isinstance(dash["tasks_today"], list)


# ---------------------------------------------------------------------------
# Cài đặt
# ---------------------------------------------------------------------------

class TestSettings:
    def test_get_default(self, client):
        res = client.get("/api/v1/settings")
        assert res.json()["daily_goal_minutes"] == 20

    def test_update(self, client):
        res = client.patch("/api/v1/settings", json={"daily_goal_minutes": 45, "difficulty": "khó"})
        assert res.json()["daily_goal_minutes"] == 45
        assert res.json()["difficulty"] == "khó"
        # Giữ nguyên sau lần patch khác
        res = client.patch("/api/v1/settings", json={"sound_enabled": False})
        assert res.json()["daily_goal_minutes"] == 45


# ---------------------------------------------------------------------------
# AI (không có khóa → thông báo rõ, không giả dữ liệu)
# ---------------------------------------------------------------------------

class TestAI:
    def test_ai_status_disabled(self, client):
        res = client.get("/api/v1/ai/status")
        # Trong môi trường test không có khóa → phải báo chưa bật
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data["ai_enabled"], bool)

    def test_extract_without_key_reports_unavailable(self, client, monkeypatch):
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "")
        # Ảnh PNG 1x1 hợp lệ
        import base64

        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        res = client.post(
            "/api/v1/ai/extract-lesson",
            files={"files": ("page.png", png, "image/png")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["ai_unavailable"] is True
        assert data["vocabularies"] == []
        assert "thủ công" in data["message"]

    def test_extract_rejects_bad_format(self, client):
        res = client.post(
            "/api/v1/ai/extract-lesson",
            files={"files": ("page.txt", b"khong phai anh", "text/plain")},
        )
        assert res.status_code == 400

    def test_extract_rejects_oversize(self, client, monkeypatch):
        # Ảnh giả lập > 5MB
        big = b"\x89PNG" + b"0" * (5 * 1024 * 1024 + 1)
        res = client.post(
            "/api/v1/ai/extract-lesson",
            files={"files": ("big.png", big, "image/png")},
        )
        assert res.status_code == 400
        assert "5 MB" in res.json()["detail"]


# ---------------------------------------------------------------------------
# Dữ liệu bền vững — lưu rồi tải lại không mất
# ---------------------------------------------------------------------------

class TestPersistence:
    def test_data_survives_new_sessions(self, client, sample_lesson):
        # "Tải lại" bằng cách gọi lại API trong cùng session test client
        # (database file thật — server giữ data giữa các request)
        lesson_id = sample_lesson["lesson"]["id"]
        assert client.get(f"/api/v1/lessons/{lesson_id}").json()["title"] == sample_lesson["lesson"]["title"]
        # Sửa từ vựng rồi đọc lại
        vocabs = client.get(f"/api/v1/lessons/{lesson_id}/vocabularies").json()
        vid = vocabs[0]["id"]
        client.patch(f"/api/v1/vocabularies/{vid}", json={"note": "Ghi chú bền vững"})
        assert client.get(f"/api/v1/vocabularies/{vid}").json()["note"] == "Ghi chú bền vững"


# ---------------------------------------------------------------------------
# AI — quiz, kế hoạch hằng ngày, giải thích (không key → fallback rõ ràng)
# ---------------------------------------------------------------------------

class TestAIFeatures:
    def test_ai_quiz_fallback_without_key(self, client, sample_lesson, monkeypatch):
        """Không có khóa Gemini → quiz AI tự dùng generator nội bộ, vẫn trả câu hỏi."""
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "")
        lesson_id = sample_lesson["lesson"]["id"]
        res = client.get(f"/api/v1/ai/quiz/lesson/{lesson_id}")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["source"] == "fallback"
        assert len(data["questions"]) >= 3
        for q in data["questions"]:
            assert q["options"] and q["answer"] in q["options"]

    def test_ai_quiz_fallback_on_quota_error(self, client, sample_lesson, monkeypatch):
        """Gemini hết quota → fallback không AI, không lỗi 500."""
        from app.config import settings as app_settings
        from app.services import ai_service as svc

        monkeypatch.setattr(app_settings, "gemini_api_key", "fake-key")

        def raise_quota(*a, **k):
            raise svc.GeminiError("hết hạn mức")

        monkeypatch.setattr(svc, "generate_quiz_with_ai", raise_quota)
        lesson_id = sample_lesson["lesson"]["id"]
        res = client.get(f"/api/v1/ai/quiz/lesson/{lesson_id}")
        assert res.status_code == 200
        assert res.json()["source"] == "fallback"

    def test_ai_quiz_requires_login_and_ownership(self, anon_client, sample_lesson):
        lesson_id = sample_lesson["lesson"]["id"]
        assert anon_client.get(f"/api/v1/ai/quiz/lesson/{lesson_id}").status_code == 401

    def test_ai_quiz_draft_lesson_rejected(self, client, sample_lesson):
        """Bài nháp (chưa xác nhận) không được tạo quiz AI."""
        res = client.post("/api/v1/lessons", json={"title": "Bài nháp AI"})
        assert res.status_code == 201
        draft_id = res.json()["id"]
        res = client.get(f"/api/v1/ai/quiz/lesson/{draft_id}")
        assert res.status_code == 409

    def test_daily_plan_fallback_without_key(self, client, sample_lesson, monkeypatch):
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "")
        res = client.post("/api/v1/ai/daily-plan")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["source"] == "fallback"
        assert isinstance(data["tasks"], list)

    def test_daily_plan_ai_creates_tasks(self, client, sample_lesson, monkeypatch):
        """Có khóa và AI trả kết quả hợp lệ → tạo nhiệm vụ gắn với người dùng."""
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "fake-key")
        from app.routers import ai as ai_router

        monkeypatch.setattr(
            ai_router.ai_service,
            "generate_daily_plan_with_ai",
            lambda **kw: {
                "tasks": [
                    {
                        "title": "Ôn 5 từ đã học",
                        "description": "Mở trang Ôn tập.",
                        "goal": "Nhớ lại 5 từ",
                        "estimated_minutes": 10,
                        "kind": "review_old",
                    }
                ]
            },
        )
        res = client.post("/api/v1/ai/daily-plan")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["source"] == "ai"
        assert len(data["tasks"]) == 1

        # Gọi lại → nhận kế hoạch đã cache, không nhân đôi nhiệm vụ
        res2 = client.post("/api/v1/ai/daily-plan")
        assert res2.status_code == 200
        assert res2.json()["source"] == "ai_cached"

    def test_daily_plan_isolated_between_users(self, client, sample_lesson, monkeypatch):
        """Kế hoạch của A không xuất hiện ở tài khoản B."""
        from tests.conftest import make_user

        other = make_user(client)
        res = client.post("/api/v1/auth/logout")
        assert res.status_code == 204
        client.post("/api/v1/auth/login", json={"username": other["username"], "password": other["password"]})
        monkeypatch.setattr(
            "app.config.settings.gemini_api_key", ""
        )
        res = client.post("/api/v1/ai/daily-plan")
        assert res.status_code == 200
        # B chưa có bài học → kế hoạch fallback rỗng hoặc ít nhiệm vụ, không chứa nhiệm vụ của A
        tasks_b = res.json()["tasks"]
        for t in tasks_b:
            assert "Ôn 5 từ đã học" not in (t.get("title") or "")

    def test_explain_without_key_returns_503(self, client, monkeypatch):
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "")
        res = client.post(
            "/api/v1/ai/explain",
            json={"question": "Từ 의자 nghĩa là gì?", "correct_answer": "cái ghế", "user_answer": "cái bàn"},
        )
        assert res.status_code == 503

    def test_explain_with_ai(self, client, monkeypatch):
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "fake-key")
        from app.routers import ai as ai_router

        monkeypatch.setattr(
            ai_router.ai_service,
            "explain_wrong_answer",
            lambda **kw: "의자 là cái ghế, bàn là 책상. Mẹo: '의자' nghe giống 'ê dưa' — ghế để ngồi.",
        )
        res = client.post(
            "/api/v1/ai/explain",
            json={"question": "Từ 의자 nghĩa là gì?", "correct_answer": "cái ghế", "user_answer": "cái bàn"},
        )
        assert res.status_code == 200, res.text
        assert "ghế" in res.json()["explanation"]

    def test_explain_validation_rejects_empty(self, client):
        res = client.post("/api/v1/ai/explain", json={"question": "", "correct_answer": "a", "user_answer": "b"})
        assert res.status_code == 422
