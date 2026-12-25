"""Sinh trắc nghiệm tình huống 25 câu từ toàn bộ kiến thức đã học.

Ưu tiên câu hỏi tình huống bằng tiếng Việt với đáp án tiếng Hàn, ví dụ:
"Đồ vật nào dùng để ngồi trong lớp học?" → 의자.
Danh sách câu hỏi được xáo trộn; không trùng lặp cùng một câu hỏi với cùng từ.
"""
from __future__ import annotations

import random
from typing import Any

from app.models import GrammarPoint, Vocabulary

TOTAL_QUESTIONS = 25

# Mẫu tình huống: {context} chứa nghĩa tiếng Việt của từ
SITUATION_TEMPLATES = [
    "Bạn muốn gọi món {vi} trong quán cà phê Hàn Quốc. Bạn cần từ nào?",
    "Đồ vật nào có nghĩa là \"{vi}\"?",
    "Ở {vi}, người Hàn thường nói từ nào?",
    "Từ tiếng Hàn nào dùng để chỉ {vi}?",
    "Nếu bạn thấy \"{vi}\" trong sách, từ đó sẽ là gì?",
    "Bạn cần nói về {vi} với bạn Hàn. Từ nào phù hợp?",
]

SIMPLE_TEMPLATES = [
    "Từ \"{ko}\" có nghĩa là gì?",
    "\"{ko}\" trong tiếng Việt nghĩa là:",
    "Khi người Hàn nói \"{ko}\", họ muốn nói về:",
]


def build_situational_quiz(
    vocabularies: list[Vocabulary],
    grammars: list[GrammarPoint],
    num_questions: int = TOTAL_QUESTIONS,
) -> list[dict[str, Any]]:
    """Sinh câu hỏi tình huống. Ưu tiên từ vựng (80%), bổ sung ngữ pháp (20%).

    Đảm bảo: mỗi câu chỉ có MỘT đáp án đúng nhất, phương án nhiễu hợp lý,
    không trùng lặp. Trả về ít hơn num_questions nếu nội dung không đủ.
    """
    if not vocabularies and not grammars:
        return []

    random.shuffle(vocabularies)
    chosen_vocab = list(vocabularies)
    chosen_grammar = list(grammars)

    # Kho đáp án nhiễu: toàn bộ từ đã học + pool nền tảng
    pool_vi = [v.vietnamese for v in vocabularies]
    pool_ko = [v.korean for v in vocabularies]

    from app.services.quiz_generator import EXTRA_VOCAB_POOL

    pool_ko += [p["korean"] for p in EXTRA_VOCAB_POOL]
    pool_vi += [p["vietnamese"] for p in EXTRA_VOCAB_POOL]

    questions: list[dict[str, Any]] = []
    used_prompts: set[str] = set()

    # Sinh đủ số câu: đi qua danh sách từ nhiều vòng, xoay vòng dạng câu
    # (tình huống vi→ko, nhận diện ko→vi) để cùng một từ có câu mới ở vòng sau.
    round_num = 0
    while len(questions) < num_questions and chosen_vocab:
        made_this_round = False
        for i, v in enumerate(chosen_vocab):
            if len(questions) >= num_questions:
                break
            if v.vietnamese in (None, "") or v.korean in (None, ""):
                continue
            situational = (i + round_num) % 10 < 7
            template_key = f"r{round_num}:{'sit' if situational else 'simple'}:{v.id}"
            if template_key in used_prompts:
                continue
            used_prompts.add(template_key)
            made_this_round = True

            if situational:
                # Tình huống tiếng Việt → đáp án tiếng Hàn
                template = SITUATION_TEMPLATES[(i + round_num) % len(SITUATION_TEMPLATES)]
                prompt = template.format(vi=v.vietnamese)
                correct = v.korean
                distractors = _pick(pool_ko, correct, 3)
            else:
                # Nhận diện từ → chọn nghĩa
                template = SIMPLE_TEMPLATES[(i + round_num) % len(SIMPLE_TEMPLATES)]
                prompt = template.format(ko=v.korean)
                correct = v.vietnamese
                distractors = _pick(pool_vi, correct, 3)

            options = [correct] + distractors
            if len(options) < 3:
                continue
            random.shuffle(options)
            questions.append(
                {
                    "type": "choice",
                    "mode": "situational" if situational else "recognize",
                    "question": prompt,
                    "options": options,
                    "answer": correct,
                    "vocab_id": v.id,
                    "explanation_vi": f"{v.korean} = {v.vietnamese}" + (f" ({v.pos})" if v.pos else ""),
                }
            )
        if not made_this_round:
            break  # không còn tổ hợp câu mới
        round_num += 1

    # Bổ sung câu ngữ pháp
    for g in chosen_grammar:
        if len(questions) >= num_questions:
            break
        key = f"grammar:{g.id}"
        if key in used_prompts or not g.meaning:
            continue
        used_prompts.add(key)
        correct = g.structure
        distractors = _pick([x.structure for x in grammars] + [p["structure"] for p in _extra_grammar()], correct, 3)
        options = [correct] + distractors
        if len(options) < 3:
            continue
        random.shuffle(options)
        questions.append(
            {
                "type": "choice",
                "mode": "grammar_meaning",
                "question": f"Để diễn đạt \"{g.meaning}\", cấu trúc nào phù hợp?",
                "options": options,
                "answer": correct,
                "grammar_id": g.id,
                "explanation_vi": f"{g.structure}: {g.usage or g.meaning}",
            }
        )

    random.shuffle(questions)
    return questions[:num_questions]


def _pick(pool: list[str], correct: str, n: int) -> list[str]:
    candidates = [c for c in dict.fromkeys(pool) if c and c != correct]
    random.shuffle(candidates)
    return candidates[:n]


def _extra_grammar() -> list[dict[str, Any]]:
    from app.services.quiz_generator import EXTRA_GRAMMAR_POOL

    return EXTRA_GRAMMAR_POOL
