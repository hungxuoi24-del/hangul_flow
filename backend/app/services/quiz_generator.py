"""Sinh bài tập (quiz) từ từ vựng và ngữ pháp đã xác nhận.

Mọi câu hỏi đều dựa trên nội dung có trong database (bài học đã xác nhận).
Câu hỏi và đáp án nhiễu (distractor) chỉ lấy từ chính nội dung người học đang có,
nếu không đủ sẽ lấy từ bộ mẫu tiếng Hàn cơ bản do hệ thống cung cấp —
được ghi rõ là kiến thức bổ sung, không bịa rằng nó nằm trong sách.
"""
from __future__ import annotations

import random
from typing import Any

from app.models import GrammarPoint, Vocabulary

# Bộ mẫu bổ sung — dùng khi database chưa đủ từ để tạo đáp án nhiễu.
# Đây là kiến thức nền tảng TOPIK I, không nằm trong bài học của người học.
EXTRA_VOCAB_POOL: list[dict[str, str]] = [
    {"korean": "학생", "vietnamese": "học sinh"},
    {"korean": "선생님", "vietnamese": "giáo viên"},
    {"korean": "집", "vietnamese": "nhà"},
    {"korean": "학교", "vietnamese": "trường học"},
    {"korean": "책", "vietnamese": "sách"},
    {"korean": "물", "vietnamese": "nước"},
    {"korean": "밥", "vietnamese": "cơm"},
    {"korean": "친구", "vietnamese": "bạn bè"},
    {"korean": "나라", "vietnamese": "đất nước"},
    {"korean": "사람", "vietnamese": "con người"},
    {"korean": "커피", "vietnamese": "cà phê"},
    {"korean": "가방", "vietnamese": "cái cặp"},
    {"korean": "창문", "vietnamese": "cửa sổ"},
    {"korean": "문", "vietnamese": "cái cửa"},
    {"korean": "책상", "vietnamese": "cái bàn"},
    {"korean": "의자", "vietnamese": "cái ghế"},
    {"korean": "고양이", "vietnamese": "con mèo"},
    {"korean": "개", "vietnamese": "con chó"},
    {"korean": "시계", "vietnamese": "đồng hồ"},
    {"korean": "전화", "vietnamese": "điện thoại"},
    {"korean": "이름", "vietnamese": "tên"},
    {"korean": "한국", "vietnamese": "Hàn Quốc"},
    {"korean": "베트남", "vietnamese": "Việt Nam"},
    {"korean": "오늘", "vietnamese": "hôm nay"},
    {"korean": "내일", "vietnamese": "ngày mai"},
    {"korean": "어제", "vietnamese": "hôm qua"},
]

EXTRA_GRAMMAR_POOL: list[dict[str, Any]] = [
    {
        "structure": "N이에요/예요",
        "meaning": "là (thì, là) — câu khẳng định đơn giản với danh từ",
        "usage": "Danh từ kết thúc phụ âm dùng 이에요, nguyên âm dùng 예요.",
        "examples": [{"ko": "저는 학생이에요.", "vi": "Tôi là học sinh."}],
    },
    {
        "structure": "N은/는",
        "meaning": "trợ từ chủ đề",
        "usage": "은 dùng sau phụ âm, 는 dùng sau nguyên âm.",
        "examples": [{"ko": "이것은 책이에요.", "vi": "Đây là sách."}],
    },
    {
        "structure": "N을/를",
        "meaning": "trợ từ tân ngữ",
        "usage": "을 dùng sau phụ âm, 를 dùng sau nguyên âm.",
        "examples": [{"ko": "밥을 먹어요.", "vi": "Ăn cơm."}],
    },
    {
        "structure": "V-아요/어요",
        "meaning": "thể lịch sự thời hiện tại của động từ",
        "usage": "Nguyên âm cuối cùng là ㅏ/ㅗ thêm 아요, còn lại thêm 어요.",
        "examples": [{"ko": "가다 → 가요", "vi": "đi"}],
    },
    {
        "structure": "N에 있어요/없어요",
        "meaning": "có/không có (ở) tại một nơi",
        "usage": "Nơi chốn + 에, sau đó là 있어요 (có) hoặc 없어요 (không có).",
        "examples": [{"ko": "책상 위에 책이 있어요.", "vi": "Trên bàn có quyển sách."}],
    },
]


def _pick_distractors(
    pool: list[dict[str, str]],
    correct_key: str,
    answer_key: str,
    n: int,
    exclude: set[str],
) -> list[str]:
    candidates = list({p[answer_key] for p in pool})  # dedupe
    candidates = [c for c in candidates if c != exclude and c]
    random.shuffle(candidates)
    return candidates[:n]


def build_vocab_quiz(
    vocabularies: list[Vocabulary],
    num_questions: int = 10,
) -> list[dict[str, Any]]:
    """Sinh câu hỏi trắc nghiệm từ vựng: ko→vi, vi→ko, nghe và nhận diện."""
    if not vocabularies:
        return []
    random.shuffle(vocabularies)
    chosen = vocabularies[:num_questions]

    # Kho đáp án nhiễu: nghĩa/từ từ database trước, sau đó bổ sung bộ mẫu
    pool = [{"korean": v.korean, "vietnamese": v.vietnamese} for v in vocabularies]
    pool += EXTRA_VOCAB_POOL

    questions: list[dict[str, Any]] = []
    for i, v in enumerate(chosen):
        mode = ["ko_to_vi", "vi_to_ko", "listen", "fill_blank"][i % 4]
        q: dict[str, Any]
        if mode == "ko_to_vi":
            correct = v.vietnamese
            distractors = _pick_distractors(pool, "korean", "vietnamese", 3, correct)
            options = [correct] + distractors
            random.shuffle(options)
            q = {
                "type": "choice",
                "mode": "ko_to_vi",
                "prompt_ko": v.korean,
                "question": f"Từ \"{v.korean}\" có nghĩa là gì?",
                "options": options,
                "answer": correct,
            }
        elif mode == "vi_to_ko":
            correct = v.korean
            distractors = _pick_distractors(pool, "vietnamese", "korean", 3, correct)
            options = [correct] + distractors
            random.shuffle(options)
            q = {
                "type": "choice",
                "mode": "vi_to_ko",
                "prompt_vi": v.vietnamese,
                "question": "Từ tiếng Hàn nào mang nghĩa trên?",
                "options": options,
                "answer": correct,
            }
        elif mode == "listen":
            correct = v.vietnamese
            distractors = _pick_distractors(pool, "korean", "vietnamese", 3, correct)
            options = [correct] + distractors
            random.shuffle(options)
            q = {
                "type": "listen",
                "mode": "listen",
                "audio_text": v.korean,
                "question": "Nghe và chọn nghĩa đúng.",
                "options": options,
                "answer": correct,
            }
        else:
            # Điền từ vào câu ví dụ
            example_ko = v.example_ko
            example_vi = v.example_vi
            if example_ko and v.korean in example_ko and len(v.korean) >= 1:
                blanked = example_ko.replace(v.korean, "___", 1)
                correct = v.korean
                distractors = _pick_distractors(pool, "vietnamese", "korean", 3, correct)
                options = [correct] + distractors
                random.shuffle(options)
                q = {
                    "type": "fill_blank",
                    "mode": "fill_blank",
                    "prompt": blanked,
                    "prompt_vi": example_vi or "",
                    "question": "Điền từ phù hợp vào chỗ trống.",
                    "options": options,
                    "answer": correct,
                }
            else:
                correct = v.korean
                distractors = _pick_distractors(pool, "vietnamese", "korean", 3, correct)
                options = [correct] + distractors
                random.shuffle(options)
                q = {
                    "type": "choice",
                    "mode": "vi_to_ko",
                    "prompt_vi": v.vietnamese,
                    "question": "Từ tiếng Hàn nào mang nghĩa trên?",
                    "options": options,
                    "answer": correct,
                }
        q["vocab_id"] = v.id
        q["explanation_vi"] = f"{v.korean} nghĩa là \"{v.vietnamese}\"."
        if v.example_ko:
            q["extra_example"] = {"ko": v.example_ko, "vi": v.example_vi or ""}
        questions.append(q)
    return questions


def build_grammar_quiz(
    grammar_points: list[GrammarPoint],
    num_questions: int = 6,
) -> list[dict[str, Any]]:
    """Sinh câu hỏi ngữ pháp: chọn cấu trúc đúng, điền phần còn thiếu."""
    if not grammar_points:
        return []
    random.shuffle(grammar_points)
    chosen = grammar_points[:num_questions]
    pool = [
        {"structure": g.structure, "meaning": g.meaning}
        for g in grammar_points
    ] + EXTRA_GRAMMAR_POOL

    questions: list[dict[str, Any]] = []
    for g in chosen:
        correct = g.meaning
        others = [p["meaning"] for p in pool if p["structure"] != g.structure]
        distractors: list[str] = []
        for m in others:
            if m != correct and m not in distractors:
                distractors.append(m)
        distractors = distractors[:3]
        options = ([correct] + distractors) if len(distractors) >= 2 else None
        if options and len(options) >= 3:
            random.shuffle(options)
            questions.append(
                {
                    "type": "choice",
                    "mode": "grammar_meaning",
                    "prompt_ko": g.structure,
                    "question": f"Cấu trúc \"{g.structure}\" dùng khi nào?",
                    "options": options,
                    "answer": correct,
                    "grammar_id": g.id,
                    "explanation_vi": f"{g.structure}: {g.usage or g.meaning}",
                }
            )
    return questions


def build_final_test(
    vocabularies: list[Vocabulary],
    grammar_points: list[GrammarPoint],
    num_questions: int = 8,
) -> list[dict[str, Any]]:
    """Kiểm tra cuối buổi: trộn câu hỏi từ vựng và ngữ pháp."""
    vq = build_vocab_quiz(vocabularies, num_questions=num_questions // 2 + 1)
    gq = build_grammar_quiz(grammar_points, num_questions=num_questions // 2)
    combined = vq + gq
    random.shuffle(combined)
    return combined[:num_questions]
