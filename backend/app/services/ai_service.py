"""Tích hợp AI (Google Gemini) — OCR ảnh, tạo quiz, giao bài tập hằng ngày, giải thích câu sai.

Nguyên tắc an toàn:
- Không có API key → trả về ai_unavailable=True, KHÔNG giả lập dữ liệu.
- Thuật toán SRS và tính điểm thông thường KHÔNG gọi AI — AI chỉ hỗ trợ sinh nội dung.
- Ảnh gửi đi Gemini API (vision) — người dùng được thông báo trước.
- Kết quả AI luôn ở tầng draft: người dùng phải xem và xác nhận trước khi lưu.
- Có timeout, giới hạn retry, xử lý quota; lỗi API luôn trả thông báo tiếng Việt thân thiện.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# Giới hạn ảnh: 5 MB, chỉ nhận png/jpeg/webp/gif
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "image/gif"}

AI_TIMEOUT_SECONDS = 60
AI_MAX_RETRIES = 2  # 1 lần chính + 1 retry
MAX_OUTPUT_TOKENS = 8192

EXTRACT_SYSTEM_PROMPT = """Bạn là trợ lý giảng dạy tiếng Hàn cho người Việt mới bắt đầu (hướng đến TOPIK I/II).
Nhận nội dung trích từ ảnh trang sách/ghi chú tiếng Hàn và trả về JSON với 2 mảng:

1. "vocabularies": từ vựng xuất hiện trực tiếp trong nội dung. Mỗi phần tử:
   - korean: từ tiếng Hàn (chính tả chuẩn)
   - vietnamese: nghĩa tiếng Việt phổ biến nhất
   - pos: từ loại ("danh từ", "động từ", "tính từ", "trạng từ", "đại từ", "trợ từ", "số từ"...)
   - pronunciation: cách đọc phiên âm tiếng Việt/romaja (nếu nhận ra)
   - example_ko: một câu ví dụ ngắn tự nhiên dùng từ này
   - example_vi: bản dịch câu ví dụ
   - note: ghi chú cách dùng ngắn gọn (tiếng Việt)
   Chỉ lấy từ KHÔNG phải tên riêng, KHÔNG phải particle trơ, tối đa 30 từ.

2. "grammar_points": cấu trúc ngữ pháp xuất hiện trong nội dung. Mỗi phần tử:
   - structure: cấu trúc dạng viết tắt (vd: "N에 있어요/없어요", "V-고 싶다")
   - meaning: ý nghĩa bằng tiếng Việt dễ hiểu
   - usage: cách sử dụng (tiếng Việt)
   - conjugation: quy tắc kết hợp với danh từ/động từ/tính từ nếu có
   - examples: [{ko, vi}] 2-3 câu ví dụ chính xác ngữ pháp, kết thúc lịch sự (-요)
   - comparison: so sánh với cấu trúc dễ nhầm (nếu có)
   - common_mistake: lỗi người Việt thường mắc với cấu trúc này
   Chỉ lấy cấu trúc THẬT SỰ có trong nội dung. Tối đa 10 cấu trúc.

Ngoài ra, thêm khóa "uncertain": mảng các đoạn bạn không chắc chắn đã nhận diện đúng
(vd: chữ mờ, ký tự nghi ngờ), nêu rõ đoạn nào.

Chỉ trả về JSON hợp lệ, không kèm văn bản hay markdown ngoài JSON.

Nội dung từ ảnh (có thể nhận diện không hoàn hảo):
"""


class GeminiError(Exception):
    """Lỗi gọi Gemini API — message luôn là thông báo tiếng Việt an toàn để hiển thị."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def is_enabled() -> bool:
    return bool(settings.gemini_api_key)


def _check_image(data: bytes, mime: str) -> str | None:
    """Trả về thông báo lỗi nếu ảnh không hợp lệ."""
    if mime not in ALLOWED_MIME:
        return "Định dạng ảnh không được hỗ trợ. Vui lòng dùng PNG, JPEG, WebP hoặc GIF."
    if len(data) == 0:
        return "Tệp ảnh trống."
    if len(data) > MAX_IMAGE_BYTES:
        return "Ảnh quá lớn (tối đa 5 MB). Vui lòng chụp lại với dung lượng nhỏ hơn."
    return None


def _call_gemini(parts: list[dict], json_mode: bool = True) -> str:
    """Gọi Gemini generateContent, trả về text. Retry khi lỗi tạm thời (429/5xx/network).

    json_mode=True ép model trả JSON thuần (dùng cho extract/quiz/plan).
    json_mode=False trả văn bản thường (dùng cho giải thích câu sai).
    Ném GeminiError với thông báo tiếng Việt thân thiện.
    """
    if not settings.gemini_api_key:
        raise GeminiError(
            "Chưa cấu hình khóa Gemini API. Bạn vẫn có thể sử dụng chế độ không cần AI hoặc nhập thủ công."
        )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    headers = {"x-goog-api-key": settings.gemini_api_key}
    generation_config: dict = {"temperature": 0.4, "maxOutputTokens": MAX_OUTPUT_TOKENS}
    if json_mode:
        generation_config["responseMimeType"] = "application/json"
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": generation_config,
    }

    last_error = ""
    for attempt in range(AI_MAX_RETRIES + 1):
        try:
            resp = httpx.post(url, headers=headers, json=payload, timeout=AI_TIMEOUT_SECONDS)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_error = f"network:{type(exc).__name__}"
            if attempt < AI_MAX_RETRIES:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        if resp.status_code == 200:
            try:
                data = resp.json()
                text = "".join(
                    p.get("text", "") for c in data.get("candidates", []) for p in c.get("content", {}).get("parts", [])
                )
                if text.strip():
                    return text
            except (ValueError, KeyError, TypeError):
                pass
            last_error = "empty_response"
            break
        if resp.status_code == 429:
            last_error = "quota"
            if attempt < AI_MAX_RETRIES:
                time.sleep(2.5)
                continue
            break
        if resp.status_code in (400, 403):
            # Key sai/thiếu quyền/model không tồn tại — không retry
            body = resp.text[:200]
            logger.warning("Gemini lỗi %s: %s", resp.status_code, body)
            raise GeminiError(
                "Khóa Gemini API không hợp lệ hoặc model không khả dụng. Vui lòng kiểm tra cấu hình."
            )
        # 5xx và lỗi khác — thử lại
        last_error = f"http:{resp.status_code}"
        if attempt < AI_MAX_RETRIES:
            time.sleep(1.5 * (attempt + 1))
            continue

    if last_error == "quota":
        raise GeminiError("Gemini đã hết hạn mức miễn phí lúc này. Vui lòng thử lại sau ít phút.")
    if last_error.startswith("network") or last_error.startswith("http"):
        raise GeminiError("Không thể kết nối Gemini lúc này. Vui lòng thử lại sau.")
    raise GeminiError("Gemini không trả về kết quả hợp lệ. Vui lòng thử lại.")


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_json(raw: str) -> dict:
    try:
        data = json.loads(_strip_code_fence(raw))
    except json.JSONDecodeError as exc:
        raise GeminiError("Phản hồi AI không đúng định dạng. Vui lòng thử lại.") from exc
    if not isinstance(data, dict):
        raise GeminiError("Phản hồi AI không đúng định dạng. Vui lòng thử lại.")
    return data


# ---------------------------------------------------------------------------
# 1. Nhận diện ảnh bài học (OCR)
# ---------------------------------------------------------------------------

def extract_from_images(images: list[tuple[bytes, str]]) -> dict:
    """Gửi ảnh đến Gemini và nhận nội dung trích xuất.

    images: danh sách (bytes, mime_type).
    Trả về dict: {vocabularies, grammar_points, uncertain, ai_unavailable, message}.
    """
    if not is_enabled():
        return {
            "vocabularies": [],
            "grammar_points": [],
            "uncertain": [],
            "ai_unavailable": True,
            "message": (
                "Chưa cấu hình khóa Gemini API cho chức năng nhận diện AI. "
                "Bạn vẫn có thể nhập bài học thủ công bên dưới."
            ),
        }

    parts: list[dict] = []
    for data, mime in images:
        err = _check_image(data, mime)
        if err:
            return {"vocabularies": [], "grammar_points": [], "uncertain": [], "ai_unavailable": False, "message": err}
        b64 = base64.standard_b64encode(data).decode("ascii")
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    if not parts:
        return {"vocabularies": [], "grammar_points": [], "uncertain": [], "ai_unavailable": False, "message": "Chưa chọn ảnh nào."}

    parts.append({"text": "Hãy trích xuất từ vựng và ngữ pháp từ các ảnh trên."})
    parts.insert(0, {"text": EXTRACT_SYSTEM_PROMPT})

    try:
        raw = _call_gemini(parts)
    except GeminiError as exc:
        return {
            "vocabularies": [],
            "grammar_points": [],
            "uncertain": [],
            "ai_unavailable": True,
            "message": exc.message,
        }

    try:
        data = _parse_json(raw)
    except GeminiError as exc:
        return {
            "vocabularies": [],
            "grammar_points": [],
            "uncertain": [],
            "ai_unavailable": True,
            "message": exc.message,
        }

    from app.schemas import GrammarCreate, VocabularyCreate

    vocabs = []
    for item in data.get("vocabularies", [])[:30]:
        try:
            vocabs.append(VocabularyCreate(**item, from_ocr=True))
        except Exception:  # noqa: BLE001 — bỏ qua mục lỗi, không làm hỏng cả lô
            continue
    grammars = []
    for item in data.get("grammar_points", [])[:10]:
        try:
            grammars.append(GrammarCreate(**item, from_ocr=True))
        except Exception:  # noqa: BLE001
            continue

    return {
        "vocabularies": vocabs,
        "grammar_points": grammars,
        "uncertain": [str(u)[:500] for u in data.get("uncertain", [])[:10]],
        "ai_unavailable": False,
        "message": None,
    }


# ---------------------------------------------------------------------------
# 2. Tạo quiz bằng AI (từ bài học đã xác nhận)
# ---------------------------------------------------------------------------

def generate_quiz_with_ai(
    title: str,
    vocabs: list[dict],
    grammars: list[dict],
    num_questions: int = 8,
) -> list[dict]:
    """Sinh câu hỏi trắc nghiệm từ nội dung bài học bằng Gemini.

    vocabs/grammars: [{korean, vietnamese, ...}] — nội dung ĐÃ XÁC NHẬN của người học.
    Trả về list câu hỏi cùng schema với quiz_generator (frontend dùng chung QuizRunner).
    Ném GeminiError khi API lỗi/hết quota — router chuyển thành fallback hoặc lỗi 503.
    """
    if not vocabs and not grammars:
        raise GeminiError("Bài học chưa có nội dung để tạo câu hỏi.")
    num_questions = max(3, min(15, num_questions))

    prompt = f"""Bạn là giáo viên tiếng Hàn cho người Việt. Dựa CHỈ vào nội dung bài học dưới đây,
tạo {num_questions} câu hỏi trắc nghiệm tiếng Hàn cho người Việt mới bắt đầu.

Yêu cầu câu hỏi:
- Đa dạng 3 loại: nghĩa từ vựng (Hàn→Việt hoặc Việt→Hàn), điền từ vào câu ví dụ, chọn trợ từ/cấu trúc ngữ pháp đúng.
- 4 đáp án mỗi câu, đáp án đúng PHẢI lấy từ bài học, đáp án nhiễu hợp lý nhưng sai rõ ràng.
- "explanation_vi": giải thích ngắn gọn bằng tiếng Việt tại sao đáp án đúng.
- Nếu có thể, thêm "extra_example": {{"ko": "...", "vi": "..."}} — một câu ví dụ bổ sung.
- KHÔNG bịa từ vựng/ngữ pháp không có trong bài học.

Trả về JSON đúng schema: {{"questions": [
  {{"question": "câu hỏi tiếng Việt", "options": ["A","B","C","D"],
    "answer": "đáp án đúng (chuỗi khớp chính xác một phần tử của options)",
    "explanation_vi": "...",
    "extra_example": {{"ko": "...", "vi": "..."}}   // tùy chọn
  }}]}}

Bài học "{title}":
TỪ VỰNG: {json.dumps(vocabs, ensure_ascii=False)}
NGỮ PHÁP: {json.dumps(grammars, ensure_ascii=False)}"""

    raw = _call_gemini([{"text": prompt}])
    data = _parse_json(raw)

    from app.schemas import AIQuizQuestionOut

    questions = []
    valid_vocab_ids = {v["id"] for v in vocabs if v.get("id")}
    valid_grammar_ids = {g["id"] for g in grammars if g.get("id")}
    for q in data.get("questions", [])[:num_questions]:
        try:
            parsed = AIQuizQuestionOut(**q)
        except Exception:  # noqa: BLE001 — bỏ câu lỗi, giữ các câu hợp lệ
            continue
        out = parsed.model_dump(exclude_none=True)
        # Chỉ gắn id khi thực sự khớp nội dung bài học (tránh log sai chủ sở hữu)
        if parsed.vocab_id in valid_vocab_ids:
            out["vocab_id"] = parsed.vocab_id
        if parsed.grammar_id in valid_grammar_ids:
            out["grammar_id"] = parsed.grammar_id
        out.setdefault("mode", "ai_choice")
        questions.append(out)
    if not questions:
        raise GeminiError("Gemini không tạo được câu hỏi hợp lệ. Vui lòng thử lại.")
    return questions


# ---------------------------------------------------------------------------
# 3. Giao bài tập hằng ngày bằng AI
# ---------------------------------------------------------------------------

def generate_daily_plan_with_ai(
    goal_minutes: int,
    due_count: int,
    recent_stats: dict,
    weak_items: list[dict],
    vocab_count: int,
    grammar_count: int,
) -> dict:
    """Sinh kế hoạch học hằng ngày cá nhân hóa bằng Gemini.

    Ném GeminiError khi API lỗi — router dùng fallback task_generator không AI.
    """
    prompt = f"""Bạn là gia sư tiếng Hàn cá nhân. Dựa trên dữ liệu học tập dưới đây của một người Việt
mới bắt đầu học tiếng Hàn (hướng đến TOPIK I), tạo kế hoạch học HÔM NAY.

Dữ liệu:
- Mục tiêu thời gian: {goal_minutes} phút
- Số nội dung đến hạn ôn: {due_count}
- Tổng từ vựng đã học: {vocab_count}, điểm ngữ pháp đã học: {grammar_count}
- Thống kê gần đây: {json.dumps(recent_stats, ensure_ascii=False)}
- Nội dung yếu (nhiều lỗi): {json.dumps(weak_items[:5], ensure_ascii=False)}

Yêu cầu:
- 3-6 nhiệm vụ, tổng thời gian ước tính gần bằng mục tiêu (không vượt quá 1.5 lần).
- Bắt buộc có ít nhất 1 nhiệm vụ ôn tập nếu due_count > 0.
- Nếu có nội dung yếu, ưu tiên nhiệm vụ khắc phục chúng.
- description và goal bằng tiếng Việt, cụ thể và động viên.

Trả về JSON: {{"tasks": [{{"title": "...", "description": "...", "goal": "...",
"estimated_minutes": <số>, "kind": "một trong review_old|learn_vocab|learn_grammar|handwriting|recall|quiz|listening|final_test"}}]}}"""

    raw = _call_gemini([{"text": prompt}])
    data = _parse_json(raw)

    from app.models import TaskKind
    from app.schemas import AIPlanTaskOut

    tasks = []
    for t in data.get("tasks", [])[:8]:
        try:
            parsed = AIPlanTaskOut(**t)
        except Exception:  # noqa: BLE001
            continue
        kind = parsed.kind if parsed.kind in [k.value for k in TaskKind] else "quiz"
        minutes = max(3, min(60, parsed.estimated_minutes))
        tasks.append(
            {
                "title": parsed.title[:200],
                "description": parsed.description,
                "goal": parsed.goal[:300],
                "estimated_minutes": minutes,
                "kind": kind,
            }
        )
    if not tasks:
        raise GeminiError("Gemini không tạo được kế hoạch hợp lệ.")
    return {"tasks": tasks}


# ---------------------------------------------------------------------------
# 5. Chụp vở đối chiếu — đánh giá chữ viết tay của người học
# ---------------------------------------------------------------------------

def check_notebook(
    image_data: bytes,
    mime: str,
    assigned_items: list[dict],
) -> dict:
    """Đối chiếu ảnh vở với danh mục từ được giao.

    Trả về {items: [{korean, vietnamese, status: correct|wrong|unreadable,
    written_text?, note}], ocr_unreadable_count, ai_unavailable, message}.
    Phân biệt lỗi OCR (không đọc được chữ) với lỗi của người học (đọc được
    nhưng sai) — không dùng confidence tự khai báo của AI làm xác suất chính xác.
    """
    if not is_enabled():
        raise GeminiError(
            "Chức năng chụp vở cần Gemini API. Bạn vẫn có thể tự đối chiếu và tự đánh giá trong bước viết từ vựng."
        )
    err = _check_image(image_data, mime)
    if err:
        raise GeminiError(err)

    items_json = json.dumps(assigned_items, ensure_ascii=False)
    prompt = f"""Bạn là giáo viên chấm bài vở tiếng Hàn của học viên Việt Nam mới bắt đầu.

Dưới đây là DANH SÁCH TỪ ĐƯỢC GIAO (người học phải viết những từ này vào vở):
{items_json}

Và đây là ẢNH VỞ của người học.

Nhiệm vụ: đối chiếu TỪNG từ trong danh sách với chữ viết thực tế trên ảnh.
Phân biệt rõ HAI loại khác nhau:
- "unreadable": chữ trên ảnh mờ, lộn xộn hoặc quá xấu mà BẠN không đọc được → đây là hạn chế OCR, KHÔNG phải lỗi của người học.
- "correct" hoặc "wrong": chữ đọc được rõ ràng → so sánh với từ được giao và đánh giá đúng/sai chính tả.

Trả về JSON: {{"items": [
  {{"korean": "từ được giao", "vietnamese": "nghĩa",
    "status": "correct" | "wrong" | "unreadable",
    "written_text": "chữ bạn đọc được từ ảnh (nếu đọc được)",
    "note": "ghi chú ngắn tiếng Việt (vd: thiếu nét, nhầm nguyên âm)"}}]}}

Chỉ đánh giá những từ CÓ trong danh sách được giao. Không bịa thêm từ khác."""

    parts: list[dict] = [
        {"text": prompt},
        {"inlineData": {"mimeType": mime, "data": base64.standard_b64encode(image_data).decode("ascii")}},
    ]
    raw = _call_gemini(parts)
    data = _parse_json(raw)

    valid_statuses = {"correct", "wrong", "unreadable"}
    assigned_keys = {item.get("korean", "") for item in assigned_items}
    items = []
    for it in data.get("items", [])[:50]:
        try:
            status = str(it.get("status", "unreadable"))
            if status not in valid_statuses:
                status = "unreadable"
            korean = str(it.get("korean", ""))[:120]
            if not korean or korean not in assigned_keys:
                continue  # bỏ mục không thuộc danh sách giao
            items.append(
                {
                    "korean": korean,
                    "vietnamese": str(it.get("vietnamese", ""))[:300],
                    "status": status,
                    "written_text": str(it.get("written_text", ""))[:200],
                    "note": str(it.get("note", ""))[:500],
                }
            )
        except Exception:  # noqa: BLE001 — bỏ mục lỗi, giữ phần còn lại
            continue
    if not items:
        raise GeminiError("Không đọc được nội dung nào khớp danh sách từ được giao. Vui lòng chụp rõ vở hơn.")
    unreadable = sum(1 for it in items if it["status"] == "unreadable")
    return {
        "items": items,
        "ocr_unreadable_count": unreadable,
        "ai_unavailable": False,
        "message": None,
    }


# ---------------------------------------------------------------------------
# 4. Giải thích câu sai bằng tiếng Việt
# ---------------------------------------------------------------------------

def explain_wrong_answer(
    question: str,
    correct_answer: str,
    user_answer: str,
    context_ko: str = "",
    context_vi: str = "",
) -> str:
    """Giải thích dễ hiểu bằng tiếng Việt tại sao đáp án của người học sai.

    Trả về chuỗi giải thích (có thể kèm ví dụ tiếng Hàn). Ném GeminiError khi API lỗi.
    """
    prompt = f"""Bạn là giáo viên tiếng Hàn cho người Việt mới bắt đầu. Người học vừa trả lời SAI một câu hỏi.

Câu hỏi: {question}
Đáp án đúng: {correct_answer}
Người học đã chọn: {user_answer}
{"Ngữ cảnh câu: " + context_ko + " (" + context_vi + ")" if context_ko else ""}

Hãy giải thích ngắn gọn (3-6 câu, tiếng Việt dễ hiểu):
1. Tại sao đáp án của người học sai.
2. Tại sao đáp án đúng là đúng.
3. Một mẹo ghi nhớ hoặc một câu ví dụ tiếng Hàn ngắn (kèm dịch tiếng Việt).

Không chê trách người học. Chỉ văn bản thuần, không markdown, không JSON."""

    return _call_gemini([{"text": prompt}], json_mode=False).strip()[:2000]
