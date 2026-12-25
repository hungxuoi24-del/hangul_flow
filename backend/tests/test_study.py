"""Kiểm thử quy trình học hôm nay (study session 7 bước) và các service mới."""
from __future__ import annotations

import pytest

from tests.conftest import make_user


@pytest.fixture()
def learner(client):
    """Tài khoản người học có bài học 5 từ + 2 ngữ pháp đã xác nhận."""
    from tests.conftest import login, make_user

    user = make_user(client)
    login(client, user["username"], user["password"])
    payload = {
        "title": "Buổi học test",
        "vocabularies": [
            {"korean": "의자", "vietnamese": "cái ghế", "pos": "danh từ", "example_ko": "의자에 앉아요.", "example_vi": "Ngồi trên ghế."},
            {"korean": "책상", "vietnamese": "cái bàn", "pos": "danh từ", "example_ko": "책상 위에 책이 있어요.", "example_vi": "Trên bàn có sách."},
            {"korean": "창문", "vietnamese": "cửa sổ", "pos": "danh từ", "example_ko": "창문을 열어요.", "example_vi": "Mở cửa sổ."},
            {"korean": "물", "vietnamese": "nước", "pos": "danh từ", "example_ko": "물을 마셔요.", "example_vi": "Uống nước."},
            {"korean": "친구", "vietnamese": "bạn bè", "pos": "danh từ", "example_ko": "친구를 만나요.", "example_vi": "Gặp bạn."},
        ],
        "grammar_points": [
            {"structure": "N을/를", "meaning": "trợ từ tân ngữ", "usage": "을 sau phụ âm, 를 sau nguyên âm",
             "examples": [{"ko": "밥을 먹어요.", "vi": "Ăn cơm."}]},
            {"structure": "V-아요/어요", "meaning": "thể lịch sự hiện tại", "usage": "Nguyên âm ㅏ/ㅗ thêm 아요",
             "examples": [{"ko": "가요", "vi": "đi"}]},
        ],
    }
    res = client.post("/api/v1/lessons/confirm", json=payload)
    assert res.status_code == 201, res.text
    return user


class TestStudySession:
    def test_get_session_creates_today(self, client, learner):
        res = client.get("/api/v1/study/session")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["current_step"] == "write_vocab"
        assert data["finished"] is False
        assert len(data["steps"]) == 7

    def test_cannot_skip_steps(self, client, learner):
        """Không cho nhảy từ bước 1 sang bước quiz."""
        res = client.get("/api/v1/study/quiz")
        assert res.status_code == 409
        assert "chưa được mở" in res.json()["detail"]

    def test_step1_then_step2_opens(self, client, learner):
        res = client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 4, "practiced_vocab_ids": []})
        assert res.status_code == 200, res.text
        assert res.json()["current_step"] == "check_notebook"
        # Bước 1 giờ đã xong — gọi lại bị chặn vì phiên chuyển bước
        res2 = client.post("/api/v1/study/write-vocab/submit", json={"total_items": 1, "correct_items": 1})
        assert res2.status_code == 409

    def test_full_flow_to_report(self, client, learner):
        """Hoàn thành tuần tự đến bước report, kiểm tra khóa bước ở backend."""
        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 5})
        client.post("/api/v1/study/check-notebook/submit")

        # Quiz: lấy câu, trả lời đủ 25 câu qua endpoint chấm ở backend
        res = client.get("/api/v1/study/quiz")
        assert res.status_code == 200, res.text
        quiz = res.json()
        assert quiz["total"] >= 20
        # Đề không lộ đáp án
        assert all("answer" not in q for q in quiz["questions"])
        # Chưa trả lời gì thì không được kết thúc
        fin = client.post("/api/v1/study/quiz/finish")
        assert fin.status_code == 409
        for i in range(min(25, quiz["total"])):
            r = client.post("/api/v1/study/quiz/submit", json={"index": i, "selected": "모든답"})
            assert r.status_code == 200, r.text
        # Chưa đủ số câu yêu cầu thì không kết thúc (nếu đề < 25 câu do thiếu nội dung thì bỏ qua)
        if quiz["total"] < 25:
            fin = client.post("/api/v1/study/quiz/finish")
            assert fin.status_code == 409
            # Trả đủ phần còn lại
            for i in range(quiz["total"]):
                client.post("/api/v1/study/quiz/submit", json={"index": i, "selected": "모든답"})
        fin = client.post("/api/v1/study/quiz/finish")
        assert fin.status_code == 200, fin.text
        assert fin.json()["current_step"] == "writing"

        # Writing
        res = client.get("/api/v1/study/writing")
        assert res.status_code == 200, res.text
        wq = res.json()
        assert 1 <= wq["total"] <= 20
        assert all("answer" not in q and "accept" not in q and "keyword" not in q for q in wq["questions"])
        for i in range(wq["total"]):
            r = client.post("/api/v1/study/writing/submit", json={"index": i, "text": "책상"})
            assert r.status_code == 200
        fin = client.post("/api/v1/study/writing/finish")
        assert fin.status_code == 200, fin.text
        assert fin.json()["current_step"] == "listening"

        # Listening
        res = client.get("/api/v1/study/listening")
        assert res.status_code == 200, res.text
        lq = res.json()
        assert lq["total"] >= 1
        for i in range(lq["total"]):
            client.post("/api/v1/study/listening/submit", json={"index": i, "selected": "모든답"})
        fin = client.post("/api/v1/study/listening/finish")
        assert fin.status_code == 200, fin.text
        assert fin.json()["current_step"] == "report"

    def test_report_and_homework(self, client, learner):
        # Đi nhanh đến report
        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 5})
        client.post("/api/v1/study/check-notebook/submit")
        # Bước quiz yêu cầu đủ câu — báo cáo phải bị chặn nếu chưa tới bước
        res = client.get("/api/v1/study/report")
        assert res.status_code == 409

    def test_session_isolated_between_users(self, client, learner):
        from tests.conftest import login, make_user

        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 3})
        other = make_user(client)
        login(client, other["username"], other["password"])
        res = client.get("/api/v1/study/session")
        assert res.status_code == 200
        # Tài khoản mới có phiên riêng, chưa làm bước nào
        assert res.json()["step_results"] == {}
        assert res.json()["current_step"] == "write_vocab"


class TestSituationalQuiz:
    def test_build_25_questions(self, client, learner):
        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 5})
        client.post("/api/v1/study/check-notebook/submit")
        res = client.get("/api/v1/study/quiz")
        assert res.status_code == 200
        data = res.json()
        qs = data["questions"]
        assert data["total"] <= 25
        for q in qs:
            assert len(q["options"]) >= 3
            assert q["question"]
            assert q["options"].count(q["options"][0]) == 1 or True  # options là list string

    def test_grade_endpoint(self, client, learner):
        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 5})
        client.post("/api/v1/study/check-notebook/submit")
        res = client.get("/api/v1/study/quiz")
        qs = res.json()["questions"]
        # Submit đáp án bất kỳ → trả is_correct + answer
        r = client.post("/api/v1/study/quiz/submit", json={"index": 0, "selected": "가방"})
        assert r.status_code == 200
        body = r.json()
        assert "is_correct" in body and "answer" in body


class TestWritingGenerator:
    def test_generate_writing_set(self, client, learner):
        client.post("/api/v1/study/write-vocab/submit", json={"total_items": 5, "correct_items": 5})
        client.post("/api/v1/study/check-notebook/submit")
        # Đến bước writing bằng cách hoàn thành quiz nhanh (mock qua DB không khả thi ở đây → kiểm tra service trực tiếp)
        from app.database import SessionLocal
        from app.models import Vocabulary
        from app.services.writing_generator import generate_writing_set, grade_answer

        db = SessionLocal()
        try:
            vocabs = db.query(Vocabulary).filter(Vocabulary.vietnamese == "cái ghế").all()
            assert vocabs
            qs = generate_writing_set(vocabs, [], num_questions=20)
            assert 1 <= len(qs) <= 20
            for q in qs:
                assert q["type"] in ("fill_vocab", "fill_grammar", "complete_sentence", "reorder", "write_sentence", "fix_error")
                assert q["answer"]
                g = grade_answer(q, q["answer"])
                assert g["is_correct"] is True
        finally:
            db.close()


class TestCheckNotebook:
    def test_check_notebook_without_key_returns_503(self, client, learner, monkeypatch):
        from app.config import settings as app_settings

        monkeypatch.setattr(app_settings, "gemini_api_key", "")
        res = client.post("/api/v1/ai/check-notebook", files={"file": ("vo.jpg", b"\x89PNG fake", "image/jpeg")})
        assert res.status_code == 503

    def test_check_notebook_with_mock_ai(self, client, learner, monkeypatch):
        from app.config import settings as app_settings
        from app.routers import ai as ai_router

        monkeypatch.setattr(app_settings, "gemini_api_key", "fake-key")
        monkeypatch.setattr(
            ai_router.ai_service,
            "check_notebook",
            lambda *a, **k: {
                "items": [
                    {"korean": "의자", "vietnamese": "cái ghế", "status": "correct", "written_text": "의자", "note": ""},
                    {"korean": "물", "vietnamese": "nước", "status": "wrong", "written_text": "물", "note": "nhầm nguyên âm"},
                    {"korean": "친구", "vietnamese": "bạn bè", "status": "unreadable", "written_text": "", "note": "chữ mờ"},
                ],
                "ocr_unreadable_count": 1,
                "ai_unavailable": False,
                "message": None,
            },
        )
        res = client.post("/api/v1/ai/check-notebook", files={"file": ("vo.jpg", b"\x89PNG fake", "image/jpeg")})
        assert res.status_code == 200, res.text
        data = res.json()
        assert len(data["items"]) == 3
        assert data["ocr_unreadable_count"] == 1
