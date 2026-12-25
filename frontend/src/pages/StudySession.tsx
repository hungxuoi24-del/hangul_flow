/** Buổi học hôm nay — quy trình 7 bước bắt buộc, trạng thái lưu ở backend.
 *
 * - Tiến độ khôi phục từ GET /study/session sau reload/đổi thiết bị.
 * - Không cho nhảy bước: backend trả 409, frontend hiển thị đúng bước hiện tại.
 * - Trắc nghiệm/luyện viết/luyện nghe dùng đề "stored deck" (backend sinh và lưu đề).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type QuizQuestion, type WritingQuestion, type ListeningQuestion } from "../lib/api";
import HangulKeyboard from "../components/HangulKeyboard";

// ---------------------------------------------------------------------------
// Kiểu dữ liệu session
// ---------------------------------------------------------------------------

interface SessionOut {
  id: string;
  session_date: string;
  current_step: string;
  step_label: string;
  finished: boolean;
  step_results: Record<string, Record<string, unknown>>;
  steps: { step: string; label: string; done: boolean }[];
}

interface SessionStepProps {
  session: SessionOut;
  onAdvanced: (s: SessionOut) => void;
}

const STEP_ORDER = ["write_vocab", "check_notebook", "quiz", "writing", "listening", "report", "homework"];

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function speak(text: string): void {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "ko-KR";
  window.speechSynthesis.speak(utter);
}

function pct(correct: number, answered: number): number {
  return answered > 0 ? Math.round((correct / answered) * 100) : 0;
}

function errText(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return "Đã xảy ra lỗi.";
}

// ---------------------------------------------------------------------------
// Trang chính
// ---------------------------------------------------------------------------

export default function StudySession() {
  const [session, setSession] = useState<SessionOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.get<SessionOut>("/study/session");
      setSession(data);
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="text-sm text-neutral-400">Đang tải phiên học…</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void load()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700">
          Thử lại
        </button>
      </div>
    );
  }

  if (!session) return null;

  if (session.finished) {
    return <SessionFinished />;
  }

  const step = session.current_step;
  const common: SessionStepProps = { session, onAdvanced: setSession };

  return (
    <div className="space-y-5">
      <StepHeader session={session} />
      {step === "write_vocab" && <WriteVocabStep {...common} />}
      {step === "check_notebook" && <CheckNotebookStep {...common} />}
      {step === "quiz" && <QuizStep {...common} />}
      {step === "writing" && <WritingStep {...common} />}
      {step === "listening" && <ListeningStep {...common} />}
      {step === "report" && <ReportStep {...common} />}
      {step === "homework" && <HomeworkStep {...common} />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Header: tiến trình 7 bước
// ---------------------------------------------------------------------------

function StepHeader({ session }: { session: SessionOut }) {
  const idx = STEP_ORDER.indexOf(session.current_step);
  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-4">      <div className="flex items-center justify-between">
        <h1 className="text-lg font-bold text-neutral-900">Buổi học hôm nay</h1>
        <span className="text-xs text-neutral-400">{session.session_date}</span>
      </div>
      <div className="mt-3 flex gap-1">
        {session.steps.map((s, i) => (
          <div key={s.step} className="flex-1" title={s.label}>
            <div
              className={`h-1.5 rounded-full ${
                s.done ? "bg-green-500" : i === idx ? "bg-primary-500" : "bg-neutral-200"
              }`}
            />
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-neutral-500">
        <span className="font-medium text-primary-700">{session.step_label}</span>
        <span>
          {session.steps.filter((s) => s.done).length}/{session.steps.length} bước
        </span>
      </div>
    </div>
  );
}

function SessionFinished() {
  return (
    <div className="rounded-2xl border border-green-200 bg-green-50 p-8 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-green-100 text-2xl">🎉</div>
      <h1 className="mt-4 text-lg font-bold text-green-800">Hoàn thành buổi học hôm nay!</h1>
      <p className="mt-1 text-sm text-green-700">Bài tập về nhà đã được thêm vào nhiệm vụ ngày mai.</p>
      <Link
        to="/"
        className="mt-5 inline-block rounded-xl bg-primary-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-primary-700"
      >
        Về trang chủ
      </Link>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 1 — Viết lại từ vựng (tự đánh giá, thực hành ghi SRS)
// ---------------------------------------------------------------------------

function WriteVocabStep({ onAdvanced }: SessionStepProps) {
  const [items, setItems] = useState<{ id: string; korean: string; vietnamese: string }[]>([]);
  const [idx, setIdx] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);
  const [results, setResults] = useState<{ correct: boolean }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [logFailed, setLogFailed] = useState(false);

  useEffect(() => {
    api
      .get<{ id: string; korean: string; vietnamese: string }[]>("/vocabularies?limit=20")
      .then((d) => setItems(d.slice(0, 20)))
      .catch(() => setItems([]));
  }, []);

  const done = idx >= items.length;
  const current = items[idx];

  const record = (correct: boolean) => {
    setResults((r) => [...r, { correct }]);
    if (current) {
      api
        .post("/practice/log", {
          vocabulary_id: current.id,
          log: {
            exercise_type: "write",
            is_correct: correct,
          },
        })
        .catch(() => setLogFailed(true));
    }
  };

  const next = () => {
    setShowAnswer(false);
    setIdx((i) => i + 1);
  };

  const finish = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await api.post<SessionOut>("/study/write-vocab/submit", {
        total_items: results.length,
        correct_items: results.filter((r) => r.correct).length,
        practiced_vocab_ids: items.slice(0, idx).map((it) => it.id),
      });
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    const correct = results.filter((r) => r.correct).length;
    return (
      <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-center">
        <div className="text-3xl">✍️</div>
        <h2 className="mt-2 text-base font-bold text-neutral-900">Bạn đã viết lại {results.length} từ</h2>
        <p className="mt-1 text-sm text-neutral-500">
          Tự đánh giá: {correct}/{results.length} đúng
        </p>
        <button
          onClick={() => void finish()}
          disabled={busy || results.length === 0}
          className="mt-4 rounded-xl bg-primary-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? "Đang lưu…" : "Hoàn thành bước 1"}
        </button>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
        {logFailed && <p className="mt-1 text-xs text-amber-600">Không ghi được tiến độ ôn tập (không chặn bước này).</p>}
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5">
      <p className="text-xs font-medium text-neutral-400">Câu {idx + 1}/{items.length} — hãy viết từ này vào vở, rồi tự so sánh.</p>
      <div className="mt-4 text-center">
        <div className="text-2xl font-bold text-neutral-900">{current?.vietnamese}</div>
        <button
          onClick={() => setShowAnswer(true)}
          className="mt-2 text-sm text-primary-600 hover:text-primary-700"
        >
          {showAnswer ? current?.korean : "Hiện đáp án"}
        </button>
      </div>
      <div className="mt-5 flex flex-wrap justify-center gap-3">
        <button
          onClick={() => { record(false); next(); }}
          className="rounded-xl border border-neutral-300 px-5 py-2 text-sm font-medium text-neutral-700 hover:bg-neutral-50"
        >
          Chưa đúng
        </button>
        <button
          onClick={() => { record(true); next(); }}
          className="rounded-xl bg-green-600 px-5 py-2 text-sm font-medium text-white hover:bg-green-700"
        >
          Đã viết đúng
        </button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 2 — Chụp vở và xác nhận
// ---------------------------------------------------------------------------

interface NotebookItem {
  korean: string;
  vietnamese: string;
  status: "correct" | "wrong" | "unreadable";
  written_text?: string | null;
  note?: string | null;
}

interface NotebookResult {
  items: NotebookItem[];
  ocr_unreadable_count: number;
  ai_unavailable?: boolean;
  message?: string | null;
}

function CheckNotebookStep({ onAdvanced }: SessionStepProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<NotebookResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    setResult(null);
    setPreview(f ? URL.createObjectURL(f) : null);
  };

  const analyze = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.upload<NotebookResult>("/ai/check-notebook", [file]);
      setResult(r);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await api.post<SessionOut>("/study/check-notebook/submit", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-neutral-200 bg-white p-5">
        <h2 className="text-base font-bold text-neutral-900">Chụp vở và xác nhận</h2>
        <p className="mt-1 text-sm text-neutral-500">
          Chụp trang vở bạn đã viết các từ ở bước 1. AI sẽ đối chiếu — lỗi "không đọc được" là lỗi chụp/OCR,
          lỗi "đọc được nhưng sai" là lỗi chính tả của bạn.
        </p>
        <input
          type="file"
          accept="image/*"
          capture="environment"
          onChange={pick}
          className="mt-4 w-full rounded-xl border border-neutral-300 p-2.5 text-sm"
        />
        {preview && <img src={preview} alt="Ảnh vở đã chụp" className="mt-3 max-h-64 rounded-xl object-contain" />}
        <div className="mt-4 flex flex-wrap gap-3">
          <button
            onClick={() => void analyze()}
            disabled={!file || busy}
            className="rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
          >
            {busy ? "Đang đối chiếu…" : "Đối chiếu với AI"}
          </button>
          <button
            onClick={() => void confirm()}
            disabled={busy}
            className="rounded-xl border border-neutral-300 px-5 py-2.5 text-sm font-medium text-neutral-700 hover:bg-neutral-50"
          >
            Tự đối chiếu (bỏ qua AI)
          </button>
        </div>
        {error && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      </div>

      {result && (
        <div className="rounded-2xl border border-neutral-200 bg-white p-5">
          <h3 className="text-sm font-bold text-neutral-900">Kết quả đối chiếu</h3>
          {result.message && <p className="mt-1 text-xs text-amber-600">{result.message}</p>}
          <ul className="mt-3 space-y-2">
            {result.items.map((it, i) => (
              <li key={i} className="flex items-start justify-between gap-3 rounded-xl border border-neutral-100 p-3">
                <div>
                  <div className="lang-ko font-semibold text-neutral-900">{it.korean}</div>
                  <div className="text-xs text-neutral-500">{it.vietnamese}</div>
                  {it.written_text && <div className="lang-ko text-xs text-neutral-400">Bạn viết: {it.written_text}</div>}
                  {it.note && <div className="text-xs text-neutral-400">{it.note}</div>}
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                    it.status === "correct"
                      ? "bg-green-100 text-green-700"
                      : it.status === "wrong"
                        ? "bg-red-100 text-red-700"
                        : "bg-amber-100 text-amber-700"
                  }`}
                >
                  {it.status === "correct" ? "Đúng" : it.status === "wrong" ? "Sai" : "Không đọc được"}
                </span>
              </li>
            ))}
          </ul>
          <button
            onClick={() => void confirm()}
            disabled={busy}
            className="mt-4 w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
          >
            Xác nhận và tiếp tục
          </button>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 3 — Trắc nghiệm 25 câu
// ---------------------------------------------------------------------------

function QuizStep({ onAdvanced }: SessionStepProps) {
  const [questions, setQuestions] = useState<QuizQuestion[] | null>(null);
  const [idx, setIdx] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ is_correct: boolean; answer: string; explanation_vi?: string } | null>(null);
  const [correctCount, setCorrectCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const startedRef = useRef(false);

  const loadQuiz = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const d = await api.get<{ questions: QuizQuestion[]; total: number }>("/study/quiz");
      setQuestions(d.questions);
      setIdx(0);
      setCorrectCount(0);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;
    void loadQuiz();
  }, [loadQuiz]);

  const q = questions?.[idx];

  const select = async (opt: string) => {
    if (feedback || !q) return;
    setSelected(opt);
    setBusy(true);
    try {
      const r = await api.post<{ is_correct: boolean; answer: string; explanation_vi?: string }>("/study/quiz/submit", {
        index: idx,
        selected: opt,
      });
      setFeedback(r);
      if (r.is_correct) setCorrectCount((c) => c + 1);
    } catch (e) {
      setError(errText(e));
      setSelected(null);
    } finally {
      setBusy(false);
    }
  };

  const nextQuestion = () => {
    setSelected(null);
    setFeedback(null);
    setIdx((i) => i + 1);
  };

  const finish = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await api.post<SessionOut>("/study/quiz/finish", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (error && !questions) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-5">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void loadQuiz()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm text-white">
          Thử lại
        </button>
      </div>
    );
  }

  if (!questions) {
    return <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-400">Đang tải đề trắc nghiệm…</div>;
  }

  if (idx >= questions.length) {
    const total = questions.length;
    return (
      <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-center">
        <div className="text-3xl">📋</div>
        <h2 className="mt-2 text-base font-bold text-neutral-900">Hoàn thành trắc nghiệm</h2>
        <p className="mt-1 text-sm text-neutral-500">
          {correctCount}/{total} đúng ({pct(correctCount, total)}%)
        </p>
        <button
          onClick={() => void finish()}
          disabled={busy}
          className="mt-4 rounded-xl bg-primary-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? "Đang lưu…" : "Tiếp tục bước 4"}
        </button>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5">
      <div className="flex items-center justify-between text-xs text-neutral-400">
        <span>Câu {idx + 1}/{questions.length}</span>
        <span>{correctCount} đúng</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-neutral-100">
        <div className="h-full rounded-full bg-primary-500 transition-all" style={{ width: `${(idx / questions.length) * 100}%` }} />
      </div>

      <p className="mt-4 text-base font-medium leading-relaxed text-neutral-900">{q?.question}</p>

      <div className="mt-4 space-y-2">
        {q?.options.map((opt) => {
          const isSel = selected === opt;
          const isAnswer = feedback?.answer === opt;
          let cls = "border-neutral-200 bg-white text-neutral-800 hover:border-primary-300";
          if (feedback) {
            if (isAnswer) cls = "border-green-500 bg-green-50 text-green-800";
            else if (isSel) cls = "border-red-400 bg-red-50 text-red-700";
            else cls = "border-neutral-200 bg-white text-neutral-400";
          } else if (isSel) {
            cls = "border-primary-500 bg-primary-50 text-primary-800";
          }
          return (
            <button
              key={opt}
              type="button"
              disabled={busy || !!feedback}
              onClick={() => void select(opt)}
              className={`w-full rounded-xl border px-4 py-3 text-left text-sm transition-colors ${cls}`}
            >
              <span className="lang-ko">{opt}</span>
            </button>
          );
        })}
      </div>

      {feedback && (
        <div className={`mt-4 rounded-xl p-4 ${feedback.is_correct ? "bg-green-50" : "bg-red-50"}`}>
          <p className={`text-sm font-semibold ${feedback.is_correct ? "text-green-800" : "text-red-700"}`}>
            {feedback.is_correct ? "Chính xác!" : `Chưa đúng — đáp án: ${feedback.answer}`}
          </p>
          {feedback.explanation_vi && <p className="mt-1 text-xs leading-relaxed text-neutral-600">{feedback.explanation_vi}</p>}
        </div>
      )}

      {feedback && (
        <button
          onClick={nextQuestion}
          className="mt-4 w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700"
        >
          {idx + 1 >= questions.length ? "Xem kết quả" : "Câu tiếp theo"}
        </button>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 4 — Luyện viết 20 câu
// ---------------------------------------------------------------------------

function WritingStep({ onAdvanced }: SessionStepProps) {
  const [questions, setQuestions] = useState<WritingQuestion[] | null>(null);
  const [idx, setIdx] = useState(0);
  const [text, setText] = useState("");
  const [feedback, setFeedback] = useState<{ is_correct: boolean; error_type: string | null; feedback_vi: string } | null>(null);
  const [correctCount, setCorrectCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const d = await api.get<{ questions: WritingQuestion[]; total: number }>("/study/writing");
      setQuestions(d.questions);
      setIdx(0);
      setCorrectCount(0);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const q = questions?.[idx];

  const submit = async () => {
    if (!q || !text.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.post<{ is_correct: boolean; error_type: string | null; feedback_vi: string }>("/study/writing/submit", {
        index: idx,
        text: text.trim(),
      });
      setFeedback(r);
      if (r.is_correct) setCorrectCount((c) => c + 1);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const next = () => {
    setText("");
    setFeedback(null);
    setIdx((i) => i + 1);
  };

  const finish = async () => {
    setBusy(true);
    try {
      const s = await api.post<SessionOut>("/study/writing/finish", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (error && !questions) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-5">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void load()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm text-white">Thử lại</button>
      </div>
    );
  }

  if (!questions) {
    return <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-400">Đang tải đề luyện viết…</div>;
  }

  if (idx >= questions.length) {
    return (
      <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-center">
        <div className="text-3xl">✏️</div>
        <h2 className="mt-2 text-base font-bold text-neutral-900">Hoàn thành luyện viết</h2>
        <p className="mt-1 text-sm text-neutral-500">
          {correctCount}/{questions.length} đúng ({pct(correctCount, questions.length)}%)
        </p>
        <button
          onClick={() => void finish()}
          disabled={busy}
          className="mt-4 rounded-xl bg-primary-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? "Đang lưu…" : "Tiếp tục bước 5"}
        </button>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      </div>
    );
  }

  const TYPE_LABELS: Record<string, string> = {
    fill_vocab: "Điền từ",
    fill_grammar: "Điền ngữ pháp",
    complete_sentence: "Hoàn thành câu",
    reorder: "Sắp xếp từ",
    write_sentence: "Tự viết",
    fix_error: "Sửa lỗi",
  };
  const ERR_LABELS: Record<string, string> = {
    vocab: "từ vựng",
    grammar: "ngữ pháp",
    particle: "trợ từ",
    order: "trật tự từ",
    spelling: "chính tả",
  };

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5">
      <div className="flex items-center justify-between text-xs text-neutral-400">
        <span>Câu {idx + 1}/{questions.length}</span>
        <span>{correctCount} đúng</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-neutral-100">
        <div className="h-full rounded-full bg-primary-500 transition-all" style={{ width: `${(idx / questions.length) * 100}%` }} />
      </div>

      {q && (
        <>
          <span className="mt-4 inline-block rounded-full bg-neutral-100 px-2.5 py-0.5 text-[11px] font-medium text-neutral-500">
            {TYPE_LABELS[q.type] ?? q.type}
          </span>
          <p className="mt-3 text-base font-medium leading-relaxed text-neutral-900">{q.prompt_vi}</p>
          {q.prompt_ko && <p className="lang-ko mt-1 text-sm text-neutral-600">{q.prompt_ko}</p>}
        </>
      )}

      {q?.options ? (
        <div className="mt-4 space-y-2">
          {q.options.map((opt) => (
            <button
              key={opt}
              type="button"
              disabled={!!feedback || busy}
              onClick={() => setText(opt)}
              className={`w-full rounded-xl border px-4 py-3 text-left text-sm transition-colors ${
                text === opt ? "border-primary-500 bg-primary-50" : "border-neutral-200 bg-white hover:border-primary-300"
              }`}
            >
              <span className="lang-ko">{opt}</span>
            </button>
          ))}
        </div>
      ) : (
        <div className="mt-4">
          <HangulKeyboard value={text} onChange={setText} onSubmit={feedback ? undefined : () => void submit()} disabled={busy || !!feedback} />
        </div>
      )}

      {feedback && (
        <div className={`mt-4 rounded-xl p-4 ${feedback.is_correct ? "bg-green-50" : "bg-red-50"}`}>
          <p className={`text-sm font-semibold ${feedback.is_correct ? "text-green-800" : "text-red-700"}`}>
            {feedback.is_correct ? "Chính xác!" : "Chưa đúng"}
          </p>
          {!feedback.is_correct && q && (
            <p className="lang-ko mt-1 text-sm text-neutral-800">Đáp án: {q.answer ?? ""}</p>
          )}
          <p className="mt-1 text-xs leading-relaxed text-neutral-600">{feedback.feedback_vi}</p>
          {feedback.error_type && !feedback.is_correct && (
            <p className="mt-1 text-xs text-amber-700">Loại lỗi: {ERR_LABELS[feedback.error_type] ?? feedback.error_type}</p>
          )}
        </div>
      )}

      {!feedback && (
        <button
          onClick={() => void submit()}
          disabled={busy || !text.trim()}
          className="mt-4 w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? "Đang chấm…" : "Kiểm tra"}
        </button>
      )}
      {feedback && (
        <button
          onClick={next}
          className="mt-4 w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700"
        >
          {idx + 1 >= questions.length ? "Xem kết quả" : "Câu tiếp theo"}
        </button>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 5 — Luyện nghe
// ---------------------------------------------------------------------------

function ListeningStep({ onAdvanced }: SessionStepProps) {
  const [questions, setQuestions] = useState<ListeningQuestion[] | null>(null);
  const [idx, setIdx] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ is_correct: boolean; answer: string } | null>(null);
  const [correctCount, setCorrectCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const d = await api.get<{ questions: ListeningQuestion[]; total: number }>("/study/listening");
      setQuestions(d.questions);
      setIdx(0);
      setCorrectCount(0);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const q = questions?.[idx];

  const select = async (opt: string) => {
    if (feedback || !q) return;
    setSelected(opt);
    setBusy(true);
    try {
      const r = await api.post<{ is_correct: boolean; answer: string }>("/study/listening/submit", {
        index: idx,
        selected: opt,
      });
      setFeedback(r);
      if (r.is_correct) setCorrectCount((c) => c + 1);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const next = () => {
    setSelected(null);
    setFeedback(null);
    setIdx((i) => i + 1);
  };

  const finish = async () => {
    setBusy(true);
    try {
      const s = await api.post<SessionOut>("/study/listening/finish", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (error && !questions) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-5">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void load()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm text-white">Thử lại</button>
      </div>
    );
  }

  if (!questions) {
    return <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-400">Đang tải đề luyện nghe…</div>;
  }

  if (idx >= questions.length) {
    return (
      <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-center">
        <div className="text-3xl">🎧</div>
        <h2 className="mt-2 text-base font-bold text-neutral-900">Hoàn thành luyện nghe</h2>
        <p className="mt-1 text-sm text-neutral-500">
          {correctCount}/{questions.length} đúng ({pct(correctCount, questions.length)}%)
        </p>
        <button
          onClick={() => void finish()}
          disabled={busy}
          className="mt-4 rounded-xl bg-primary-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? "Đang lưu…" : "Tiếp tục bước 6"}
        </button>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5">
      <div className="flex items-center justify-between text-xs text-neutral-400">
        <span>Câu {idx + 1}/{questions.length}</span>
        <span>{correctCount} đúng</span>
      </div>

      <div className="mt-6 flex flex-col items-center">
        <button
          onClick={() => q?.audio_text && speak(q.audio_text)}
          className="flex h-20 w-20 items-center justify-center rounded-full bg-primary-600 text-white shadow-lg hover:bg-primary-700"
          aria-label="Phát âm thanh"
        >
          <svg className="h-8 w-8" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M8 5v14l11-7z" />
          </svg>
        </button>
        <p className="mt-2 text-xs text-neutral-400">Nhấn để nghe (trình duyệt đọc giọng tiếng Hàn)</p>
      </div>

      <div className="mt-5 space-y-2">
        {q?.options.map((opt) => {
          const isSel = selected === opt;
          const isAnswer = feedback?.answer === opt;
          let cls = "border-neutral-200 bg-white text-neutral-800 hover:border-primary-300";
          if (feedback) {
            if (isAnswer) cls = "border-green-500 bg-green-50 text-green-800";
            else if (isSel) cls = "border-red-400 bg-red-50 text-red-700";
            else cls = "border-neutral-200 bg-white text-neutral-400";
          } else if (isSel) {
            cls = "border-primary-500 bg-primary-50 text-primary-800";
          }
          return (
            <button
              key={opt}
              type="button"
              disabled={busy || !!feedback}
              onClick={() => void select(opt)}
              className={`w-full rounded-xl border px-4 py-3 text-left text-sm transition-colors ${cls}`}
            >
              <span className="lang-ko">{opt}</span>
            </button>
          );
        })}
      </div>

      {feedback && (
        <div className={`mt-4 rounded-xl p-4 ${feedback.is_correct ? "bg-green-50" : "bg-red-50"}`}>
          <p className={`text-sm font-semibold ${feedback.is_correct ? "text-green-800" : "text-red-700"}`}>
            {feedback.is_correct ? "Chính xác!" : `Chưa đúng — đáp án: ${feedback.answer}`}
          </p>
        </div>
      )}

      {feedback && (
        <button
          onClick={next}
          className="mt-4 w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700"
        >
          {idx + 1 >= questions.length ? "Xem kết quả" : "Câu tiếp theo"}
        </button>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 6 — Báo cáo tổng kết
// ---------------------------------------------------------------------------

interface ReportOut {
  quiz: { correct: number; answered: number };
  writing: { correct: number; answered: number; errors: Record<string, number> };
  listening: { correct: number; answered: number };
  strengths: string[];
  weaknesses: string[];
  weak_items: { label: string; meaning: string; lapses: number }[];
}

function ReportStep({ onAdvanced }: SessionStepProps) {
  const [report, setReport] = useState<ReportOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await api.get<ReportOut>("/study/report");
      setReport(r);
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const finish = async () => {
    setBusy(true);
    try {
      const s = await api.post<SessionOut>("/study/report/finish", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (error) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-5">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void load()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm text-white">Thử lại</button>
      </div>
    );
  }

  if (!report) {
    return <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-400">Đang tổng hợp báo cáo…</div>;
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-2 sm:gap-3">
        {[
          { label: "Trắc nghiệm", ...report.quiz },
          { label: "Luyện viết", ...report.writing },
          { label: "Luyện nghe", ...report.listening },
        ].map((s) => (
          <div key={s.label} className="rounded-2xl border border-neutral-200 bg-white p-4 text-center">
            <div className="text-xs text-neutral-400">{s.label}</div>
            <div className="mt-1 text-xl font-bold text-neutral-900">{s.correct}/{s.answered}</div>
          </div>
        ))}
      </div>

      {(report.strengths.length > 0 || report.weaknesses.length > 0) && (
        <div className="rounded-2xl border border-neutral-200 bg-white p-5">
          {report.strengths.length > 0 && (
            <>
              <h3 className="text-sm font-bold text-green-800">Điểm mạnh</h3>
              <ul className="mt-2 space-y-1">
                {report.strengths.map((s, i) => (
                  <li key={i} className="text-sm text-neutral-700">✓ {s}</li>
                ))}
              </ul>
            </>
          )}
          {report.weaknesses.length > 0 && (
            <>
              <h3 className="mt-4 text-sm font-bold text-red-700">Cần cải thiện</h3>
              <ul className="mt-2 space-y-1">
                {report.weaknesses.map((s, i) => (
                  <li key={i} className="text-sm text-neutral-700">• {s}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      <button
        onClick={() => void finish()}
        disabled={busy}
        className="w-full rounded-xl bg-primary-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
      >
        {busy ? "Đang lưu…" : "Xem bài tập về nhà"}
      </button>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bước 7 — Bài tập về nhà
// ---------------------------------------------------------------------------

interface HomeworkOut {
  tasks: { kind: string; title: string; description: string; estimated_minutes: number }[];
  review_items: { id: string; korean: string; vietnamese: string }[];
  due_date: string;
}

function HomeworkStep({ onAdvanced }: SessionStepProps) {
  const [data, setData] = useState<HomeworkOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const d = await api.get<HomeworkOut>("/study/homework");
      setData(d);
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const finish = async () => {
    setBusy(true);
    try {
      const s = await api.post<SessionOut>("/study/homework/finish", {});
      onAdvanced(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (error) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-5">
        <p className="text-sm text-red-700">{error}</p>
        <button onClick={() => void load()} className="mt-3 rounded-lg bg-red-600 px-4 py-2 text-sm text-white">Thử lại</button>
      </div>
    );
  }

  if (!data) {
    return <div className="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-400">Đang tạo bài tập về nhà…</div>;
  }

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-neutral-200 bg-white p-5">
        <h2 className="text-base font-bold text-neutral-900">Bài tập về nhà ({data.due_date})</h2>
        <ul className="mt-3 space-y-3">
          {data.tasks.map((t, i) => (
            <li key={i} className="rounded-xl border border-neutral-100 p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-neutral-900">{t.title}</div>
                  <p className="mt-0.5 text-xs text-neutral-500">{t.description}</p>
                </div>
                <span className="shrink-0 text-xs text-neutral-400">{t.estimated_minutes} phút</span>
              </div>
            </li>
          ))}
        </ul>
        {data.review_items.length > 0 && (
          <div className="mt-4">
            <h3 className="text-xs font-semibold text-neutral-500">Từ cần ôn</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.review_items.map((it) => (
                <span key={it.id} className="lang-ko rounded-full bg-neutral-100 px-2.5 py-1 text-xs text-neutral-700">
                  {it.korean}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
      <button
        onClick={() => void finish()}
        disabled={busy}
        className="w-full rounded-xl bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
      >
        {busy ? "Đang lưu…" : "Hoàn thành buổi học hôm nay 🎉"}
      </button>
      <p className="text-center text-xs text-neutral-400">Nhiệm vụ đã được thêm vào danh sách ngày mai trên trang chủ.</p>
    </div>
  );
}
