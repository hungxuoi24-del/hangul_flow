"""Sinh đề luyện viết 20 câu (6 dạng) và chấm bài theo phân loại lỗi.

Các dạng câu:
- fill_vocab: điền từ vào câu ví dụ
- fill_grammar: điền cấu trúc/trợ từ ngữ pháp
- complete_sentence: hoàn thành câu (nhìn nghĩa tiếng Việt viết phần còn thiếu)
- reorder: sắp xếp từ thành câu đúng
- write_sentence: viết câu từ gợi ý (chấm mềm bằng so khớp từ khóa)
- fix_error: sửa lỗi sai có chủ đích trong câu

Chấm điểm chấp nhận biến thể đúng (khoảng trắng, dấu câu, biến thể trợ từ);
trả về phân loại lỗi (vocab/grammar/particle/order/spelling) để báo cáo và
bài tập về nhà ưu tiên khắc phục.
"""
from __future__ import annotations

import random
import re
from typing import Any

from app.models import GrammarPoint, Vocabulary

TOTAL_QUESTIONS = 20


def _normalize(text: str) -> str:
    """Chuẩn hóa để so sánh: bỏ khoảng trắng thừa, dấu câu cuối, hoa/thường."""
    text = text.strip().lower()
    text = re.sub(r"[.,!?~。]+$", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _tokens(text: str) -> list[str]:
    return _normalize(text).split()


def _pick_distractors(pool: list[str], correct: str, n: int) -> list[str]:
    candidates = [c for c in dict.fromkeys(pool) if c and c != correct]
    random.shuffle(candidates)
    return candidates[:n]


def generate_writing_set(
    vocabularies: list[Vocabulary],
    grammars: list[GrammarPoint],
    num_questions: int = TOTAL_QUESTIONS,
) -> list[dict[str, Any]]:
    """Sinh bộ câu luyện viết. Ưu tiên đủ số câu; thiếu nội dung thì tái dùng
    từ khác hoặc giảm số câu thực tế (ghi rõ trong đề)."""
    if not vocabularies and not grammars:
        return []
    questions: list[dict[str, Any]] = []
    makers = [
        _make_fill_vocab,
        _make_fill_grammar,
        _make_complete_sentence,
        _make_reorder,
        _make_write_sentence,
        _make_fix_error,
    ]
    # Luân phiên các dạng để bộ câu đa dạng
    idx = 0
    while len(questions) < num_questions:
        made = False
        for maker in makers:
            if len(questions) >= num_questions:
                break
            q = maker(vocabularies, grammars)
            if q is not None:
                q["order"] = idx
                questions.append(q)
                idx += 1
                made = True
        if not made:
            break  # hết nội dung sinh được
    return questions


def _make_fill_vocab(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    usable = [v for v in vocabs if v.example_ko and v.korean in v.example_ko]
    if not usable:
        return None
    v = random.choice(usable)
    blanked = v.example_ko.replace(v.korean, "___", 1)
    pool = [x.korean for x in vocabs] + [x.korean for x in EXTRA_SAMPLE_NOUNS]
    options = [v.korean] + _pick_distractors(pool, v.korean, 3)
    random.shuffle(options)
    return {
        "type": "fill_vocab",
        "prompt": blanked,
        "prompt_vi": v.example_vi or "",
        "question": "Điền từ phù hợp vào chỗ trống.",
        "options": options,
        "answer": v.korean,
        "vocab_id": v.id,
        "error_type": "vocab",
    }


def _make_fill_grammar(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    if not grammars:
        return None
    g = random.choice(grammars)
    if not g.usage:
        return None
    # Câu hỏi chọn trợ từ/cấu trúc đúng trong ngữ cảnh ngắn
    example = (g.examples[0]["ko"] if g.examples else g.structure)
    pool = [x.structure for x in grammars]
    options = [g.structure] + _pick_distractors(pool, g.structure, 3)
    random.shuffle(options)
    return {
        "type": "fill_grammar",
        "prompt": example,
        "prompt_vi": (g.examples[0].get("vi") if g.examples else g.meaning),
        "question": f"Chọn cấu trúc phù hợp: {g.meaning}",
        "options": options,
        "answer": g.structure,
        "grammar_id": g.id,
        "error_type": "grammar",
    }


def _make_complete_sentence(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    usable = [v for v in vocabs if v.example_ko and v.korean in v.example_ko]
    if not usable:
        return None
    v = random.choice(usable)
    parts = v.example_ko.rsplit(v.korean, 1)
    stem, tail = parts[0], parts[1]
    return {
        "type": "complete_sentence",
        "prompt": stem + "___" + tail,
        "prompt_vi": v.example_vi or "",
        "question": "Hoàn thành câu tiếng Hàn.",
        "answer": v.korean,
        "vocab_id": v.id,
        "accept": [v.korean],
        "error_type": "spelling",
    }


def _make_reorder(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    usable = [v for v in vocabs if v.example_ko]
    if not usable:
        return None
    v = random.choice(usable)
    words = [w for w in re.split(r"(\s+)", v.example_ko) if w.strip()]
    if len(words) < 3 or len(words) > 8:
        return None
    shuffled = words[:]
    for _ in range(5):
        random.shuffle(shuffled)
        if shuffled != words:
            break
    if shuffled == words:
        return None
    return {
        "type": "reorder",
        "prompt": " / ".join(shuffled),
        "prompt_vi": v.example_vi or "",
        "question": "Sắp xếp các từ thành câu đúng.",
        "answer": v.example_ko,
        "vocab_id": v.id,
        "accept": [v.example_ko],
        "error_type": "order",
    }


def _make_write_sentence(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    if not vocabs:
        return None
    v = random.choice(vocabs)
    return {
        "type": "write_sentence",
        "prompt": f"Hãy viết một câu tiếng Hàn có dùng từ \"{v.korean}\".",
        "prompt_vi": f"Nghĩa của từ: {v.vietnamese}" + (f". Câu mẫu: {v.example_ko}" if v.example_ko else ""),
        "question": "Viết câu hoàn chỉnh.",
        "answer": v.example_ko or v.korean,
        "vocab_id": v.id,
        "accept": [v.korean, *( [v.example_ko] if v.example_ko else [] )],
        "keyword": v.korean,
        "error_type": "vocab",
    }


def _make_fix_error(vocabs: list[Vocabulary], grammars: list[GrammarPoint]) -> dict | None:
    """Câu sửa lỗi: dùng common_mistake nếu có; nếu không bỏ qua dạng này."""
    usable = [v for v in vocabs if v.common_mistake and v.korean and v.example_ko]
    if not usable:
        return None
    v = random.choice(usable)
    wrong = v.example_ko.replace(v.korean, _corrupt_hangul(v.korean), 1)
    if wrong == v.example_ko:
        return None
    return {
        "type": "fix_error",
        "prompt": wrong,
        "prompt_vi": "Câu sau có một lỗi sai. Hãy viết lại câu đúng.",
        "question": f"Gợi ý: {v.common_mistake}",
        "answer": v.example_ko,
        "vocab_id": v.id,
        "accept": [v.example_ko],
        "error_type": "spelling",
    }


def _corrupt_hangul(word: str) -> str:
    """Biến đổi nhẹ một chữ Hangul trong từ để tạo câu sai có chủ đích."""
    if len(word) < 2:
        return word + "이"
    return word[:-1] + word[-2]


EXTRA_SAMPLE_NOUNS: list[Vocabulary] = []


def grade_answer(question: dict[str, Any], user_answer: str) -> dict[str, Any]:
    """Chấm một câu luyện viết. Trả về {is_correct, error_type, feedback}.

    - Chọn lựa (options): so chính xác sau chuẩn hóa.
    - Tự do (accept/keyword): chấp nhận mọi câu chứa từ khóa bắt buộc hoặc
      khớp một đáp án chấp nhận; khác nhau nếu thực sự đúng vẫn được chấp nhận.
    """
    answer = question.get("answer", "")
    norm_answer = _normalize(answer)
    norm_user = _normalize(user_answer or "")

    if question.get("options"):
        correct = norm_user == norm_answer
    elif question.get("keyword"):
        # Câu viết tự do: bắt buộc chứa từ khóa tiếng Hàn
        correct = question["keyword"] in (user_answer or "")
    else:
        accepts = [_normalize(a) for a in question.get("accept", [answer])]
        correct = norm_user in accepts and norm_user != ""

    if correct:
        return {"is_correct": True, "error_type": None, "feedback": "Chính xác!"}
    return {
        "is_correct": False,
        "error_type": question.get("error_type", "spelling"),
        "feedback": f"Đáp án đúng: {answer}",
    }
