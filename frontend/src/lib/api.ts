/** Client API tập trung — mọi lời gọi backend đi qua đây.
 *
 * URL backend cấu hình qua biến môi trường Vite:
 *  - Dev: mặc định rỗng → dùng proxy /api của Vite (vite.config.ts)
 *  - Production: để RỖNG → dùng proxy /api của Vercel (vercel.json rewrite
 *    /api/* sang Render). Cùng origin giúp cookie phiên là first-party —
 *    Safari/iOS không chặn như cookie bên thứ ba.
 *  - Chỉ đặt VITE_API_BASE khi backend chạy ở domain khác KHÔNG qua proxy.
 */
const BASE = (import.meta.env.VITE_API_BASE ?? "") + "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Lỗi xác thực → frontend chuyển đến trang đăng nhập. */
export class UnauthorizedError extends ApiError {
  constructor(message: string) {
    super(401, message);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      credentials: "include",
      headers: { "Content-Type": "application/json", ...options.headers },
      ...options,
    });
  } catch {
    throw new ApiError(0, "Không thể kết nối máy chủ. Vui lòng kiểm tra kết nối mạng.");
  }
  if (!res.ok) {
    let message = "Đã xảy ra lỗi. Vui lòng thử lại.";
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      /* giữ thông báo mặc định */
    }
    if (res.status === 401 && path !== "/auth/login" && path !== "/auth/me") {
      throw new UnauthorizedError(message);
    }
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body !== undefined ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PATCH", body: body !== undefined ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  /** Gửi danh sách ảnh (multipart) — không đặt Content-Type, trình duyệt tự thêm boundary. */
  upload: async <T>(path: string, files: File[]): Promise<T> => {
    const form = new FormData();
    for (const f of files) form.append("files", f);
    let res: Response;
    try {
      res = await fetch(`${BASE}${path}`, {
        method: "POST",
        credentials: "include",
        body: form,
      });
    } catch {
      throw new ApiError(0, "Không thể kết nối máy chủ. Vui lòng kiểm tra kết nối mạng.");
    }
    if (!res.ok) {
      let message = "Đã xảy ra lỗi khi xử lý ảnh.";
      try {
        const data = await res.json();
        if (typeof data.detail === "string") message = data.detail;
      } catch {
        /* giữ thông báo mặc định */
      }
      throw new ApiError(res.status, message);
    }
    return res.json() as Promise<T>;
  },
};

// ---------------------------------------------------------------------------
// Kiểu dữ liệu khớp với backend schemas
// ---------------------------------------------------------------------------

export interface LessonOut {
  id: string;
  title: string;
  lesson_date: string;
  class_note: string;
  source_type: "manual" | "ocr";
  status: "draft" | "confirmed";
  created_at: string;
  updated_at: string;
  vocabulary_count: number;
  grammar_count: number;
}

export interface VocabularyOut {
  id: string;
  lesson_id: string | null;
  korean: string;
  vietnamese: string;
  pos: string | null;
  pronunciation: string | null;
  example_ko: string | null;
  example_vi: string | null;
  note: string | null;
  related: string[] | null;
  common_mistake: string | null;
  is_favorite: boolean;
  from_ocr: boolean;
  created_at: string;
}

export interface GrammarExample {
  ko: string;
  vi: string;
}

export interface GrammarOut {
  id: string;
  lesson_id: string | null;
  structure: string;
  meaning: string;
  usage: string | null;
  conjugation: string | null;
  examples: GrammarExample[] | null;
  context_note: string | null;
  comparison: string | null;
  common_mistake: string | null;
  from_ocr: boolean;
  created_at: string;
}

export interface TaskOut {
  id: string;
  lesson_id: string | null;
  kind: string;
  title: string;
  description: string;
  goal: string;
  estimated_minutes: number;
  due_date: string;
  status: "pending" | "in_progress" | "done" | "skipped";
  result: Record<string, unknown> | null;
  created_at: string;
  completed_at: string | null;
}

export interface ReviewDueOut {
  vocabulary: VocabularyOut | null;
  grammar: GrammarOut | null;
  state: string;
  due_date: string;
  is_overdue: boolean;
  times_wrong: number;
}

export interface DashboardOut {
  greeting_name: string;
  tasks_today: TaskOut[];
  due_review_count: number;
  vocab_count: number;
  grammar_count: number;
  estimated_minutes_today: number;
  recent_lessons: LessonOut[];
  in_progress_lesson: { id: string; title: string } | null;
  week_practices: number;
  recent_history: { item: string | null; exercise_type: string; is_correct: boolean; created_at: string }[];
  has_data: boolean;
}

export interface ProgressOut {
  total_vocab: number;
  total_grammar: number;
  vocab_learned: number;
  vocab_mastered: number;
  grammar_practiced: number;
  recognition_accuracy: number | null;
  recall_accuracy: number | null;
  write_accuracy: number | null;
  use_accuracy: number | null;
  listening_accuracy: number | null;
  total_practices: number;
  total_reviews: number;
  total_study_minutes: number;
  weekly_practices: { date: string; count: number; correct: number }[];
  weak_items: { type: string; id: string; label: string; meaning: string; times_wrong: number }[];
}

export interface QuizQuestion {
  type: string;
  mode: string;
  question: string;
  options: string[];
  answer: string;
  prompt_ko?: string;
  prompt_vi?: string;
  prompt?: string;
  audio_text?: string;
  vocab_id?: string;
  grammar_id?: string;
  explanation_vi?: string;
  extra_example?: { ko: string; vi: string };
}

export interface AppSettings {
  daily_goal_minutes: number;
  difficulty: string;
  sound_enabled: boolean;
  show_romaja: boolean;
  [key: string]: unknown;
}

// ---------------------------------------------------------------------------
// Buổi học hôm nay (study session)
// ---------------------------------------------------------------------------

export interface StudySessionOut {
  id: string;
  session_date: string;
  current_step: string;
  step_label: string;
  finished: boolean;
  step_results: Record<string, Record<string, unknown>>;
  steps: { step: string; label: string; done: boolean }[];
}

export interface WritingQuestion {
  type: string;
  prompt_vi: string;
  prompt_ko?: string;
  options?: string[];
  answer?: string;
}

export interface ListeningQuestion {
  type: string;
  question: string;
  options: string[];
  audio_text?: string;
  prompt?: string;
}

export interface PracticeResult {
  ok: boolean;
  next_due: string;
  state: string;
  interval_days: number;
}

// ---------------------------------------------------------------------------
// AI (Gemini)
// ---------------------------------------------------------------------------

export interface AIStatus {
  ai_enabled: boolean;
}

export interface AIQuizResponse {
  questions: QuizQuestion[];
  source: "ai" | "fallback" | "ai_cached";
}

export interface DailyPlanResponse {
  source: string;
  tasks: TaskOut[];
  message: string | null;
}

export interface ExplainResponse {
  explanation: string;
}

export interface ExplainRequest {
  question: string;
  correct_answer: string;
  user_answer: string;
  context_ko?: string;
  context_vi?: string;
}

// ---------------------------------------------------------------------------
// Xác thực
// ---------------------------------------------------------------------------

export interface MeOut {
  id: string;
  username: string;
  display_name: string;
  is_admin: boolean;
}

export interface AdminUserOut {
  id: string;
  username: string;
  display_name: string;
  is_admin: boolean;
  is_active: boolean;
}

export interface AdminUserActivity {
  id: string;
  username: string;
  display_name: string;
  is_admin: boolean;
  is_active: boolean;
  created_at: string;
  vocab_count: number;
  grammar_count: number;
  practice_total: number;
  practice_correct: number;
  practice_accuracy: number | null;
  tasks_done: number;
  tasks_total: number;
  today_step: string | null;
  today_finished: boolean;
  last_active: string | null;
}
