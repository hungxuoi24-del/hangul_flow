/** Trang Phòng luyện tập — trung tâm điều phối nhiệm vụ và các chế độ luyện.
 *
 * Tab:
 *  - Nhiệm vụ hôm nay (giao từ hệ thống)
 *  - Quiz từ vựng & ngữ pháp
 *  - Luyện viết vào vở (handwriting / recall)
 *  - Luyện nghe
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  api,
  type DailyPlanResponse,
  type QuizQuestion,
  type TaskOut,
  type VocabularyOut,
} from "../lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, Spinner } from "../components/ui";
import QuizRunner from "../components/QuizRunner";
import HandwritingTrainer from "../components/HandwritingTrainer";
import ListeningTrainer from "../components/ListeningTrainer";

type Tab = "tasks" | "quiz" | "write" | "listen";

const TABS: { key: Tab; label: string }[] = [
  { key: "tasks", label: "Nhiệm vụ hôm nay" },
  { key: "quiz", label: "Trắc nghiệm" },
  { key: "write", label: "Luyện viết" },
  { key: "listen", label: "Luyện nghe" },
];

function TaskList({ onOpen }: { onOpen: (task: TaskOut) => void }) {
  const [tasks, setTasks] = useState<TaskOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [planNotice, setPlanNotice] = useState<string | null>(null);
  const [planning, setPlanning] = useState(false);
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    // Lấy cả nhiệm vụ quá hạn chưa xong (do_date <= hôm nay)
    api
      .get<TaskOut[]>("/tasks")
      .then((all) => {
        const today = new Date().toISOString().slice(0, 10);
        setTasks(all.filter((t) => t.due_date <= today));
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  const generatePlan = async () => {
    setPlanning(true);
    setPlanNotice(null);
    try {
      const data = await api.post<DailyPlanResponse>("/ai/daily-plan");
      if (data.source === "ai") setPlanNotice("✨ Đã tạo kế hoạch cá nhân hóa bằng AI cho hôm nay.");
      else if (data.source === "ai_cached") setPlanNotice("Bạn đã có kế hoạch AI hôm nay rồi.");
      else if (data.message) setPlanNotice(data.message);
      load();
    } catch (e) {
      setPlanNotice((e as Error).message);
    } finally {
      setPlanning(false);
    }
  };

  const setStatus = async (task: TaskOut, status: TaskOut["status"]) => {
    await api.patch(`/tasks/${task.id}/status`, { status });
    load();
  };

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  const pending = tasks.filter((t) => t.status === "pending" || t.status === "in_progress");
  const finished = tasks.filter((t) => t.status === "done" || t.status === "skipped");
  const totalMinutes = pending.reduce((s, t) => s + t.estimated_minutes, 0);

  const openByKind = (t: TaskOut) => {
    // Học nội dung mới → mở trang bài học (xem nghĩa, phát âm, ví dụ)
    if ((t.kind === "learn_vocab" || t.kind === "learn_grammar") && t.lesson_id) {
      navigate(`/lessons/${t.lesson_id}`);
      return;
    }
    onOpen({ ...t });
  };

  return (
    <div className="space-y-4">
      {pending.length === 0 && finished.length === 0 ? (
        <EmptyState
          icon="🎯"
          title="Chưa có nhiệm vụ nào hôm nay"
          description="Xác nhận một bài học để hệ thống sinh nhiệm vụ luyện tập phù hợp cho bạn."
          action={
            <Link to="/lessons/new">
              <Button>Tạo bài học mới</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="rounded-xl bg-primary-50/70 px-4 py-3 text-sm text-primary-800">
              Còn <strong>{pending.length}</strong> nhiệm vụ • khoảng <strong>{totalMinutes}</strong> phút
            </div>
            <Button size="sm" variant="secondary" onClick={() => void generatePlan()} disabled={planning}>
              {planning ? "Đang tạo kế hoạch..." : "✨ Tạo kế hoạch bằng AI"}
            </Button>
          </div>
          {planNotice && <div className="rounded-xl bg-violet-50 px-4 py-2.5 text-sm text-violet-800">{planNotice}</div>}
          <ul className="space-y-2.5">
            {[...pending, ...finished].map((t) => (
              <li key={t.id} className={`rounded-xl border px-4 py-3.5 ${t.status === "done" ? "border-emerald-100 bg-emerald-50/40" : "border-neutral-200 bg-white"}`}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className={`text-sm font-semibold ${t.status === "done" ? "text-emerald-700" : "text-neutral-900"}`}>{t.title}</span>
                      <Badge tone={t.status === "done" ? "success" : t.status === "skipped" ? "neutral" : "primary"}>
                        {t.status === "done" ? "Hoàn thành" : t.status === "pending" ? "Chờ làm" : t.status === "in_progress" ? "Đang làm" : "Đã bỏ qua"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-sm text-neutral-600">{t.description}</p>
                    <div className="mt-1.5 text-xs text-neutral-400">
                      Mục tiêu: {t.goal} • {t.estimated_minutes} phút
                    </div>
                  </div>
                  {t.status !== "done" && t.status !== "skipped" && (
                    <div className="flex shrink-0 gap-2">
                      <Button size="sm" onClick={() => openByKind(t)}>Bắt đầu</Button>
                      <Button size="sm" variant="secondary" onClick={() => void setStatus(t, "skipped")}>Bỏ qua</Button>
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export default function Practice() {
  const [params] = useSearchParams();
  const [tab, setTab] = useState<Tab>("tasks");
  const [activeQuiz, setActiveQuiz] = useState<{ questions: QuizQuestion[]; title: string; taskId?: string } | null>(null);
  const [activeWrite, setActiveWrite] = useState<{ vocabs: VocabularyOut[]; taskId?: string; mode: "recall" | "handwriting" } | null>(null);
  const [activeListen, setActiveListen] = useState<{ questions: QuizQuestion[]; taskId?: string } | null>(null);
  const [taskStartError, setTaskStartError] = useState<string | null>(null);

  // Nếu URL có ?lesson=..., mở tab nhiệm vụ và hiện gợi ý
  const lessonParam = params.get("lesson");

  const openTask = useCallback(
    async (task: TaskOut) => {
      setTaskStartError(null);
      try {
        if (task.kind === "quiz" || task.kind === "final_test") {
          const endpoint = task.kind === "final_test" && task.lesson_id ? `/quiz/final-test/${task.lesson_id}` : task.lesson_id ? `/quiz/lesson/${task.lesson_id}` : "/quiz/review";
          const data = await api.get<{ questions: QuizQuestion[] }>(endpoint);
          if (!data.questions.length) throw new Error("Chưa tạo được câu hỏi cho nhiệm vụ này.");
          setActiveQuiz({ questions: data.questions, title: task.title, taskId: task.id });
        } else if (task.kind === "listening") {
          const data = task.lesson_id
            ? await api.get<{ questions: QuizQuestion[] }>(`/quiz/lesson/${task.lesson_id}`)
            : await api.get<{ questions: QuizQuestion[] }>("/quiz/review");
          const listenQs = data.questions.filter((q) => q.type === "listen");
          if (!listenQs.length) throw new Error("Trình duyệt của bạn chưa hỗ trợ âm thanh hoặc bài chưa có nội dung nghe.");
          setActiveListen({ questions: listenQs, taskId: task.id });
        } else if (task.lesson_id) {
          const vocabs = await api.get<VocabularyOut[]>(`/lessons/${task.lesson_id}/vocabularies`);
          if (!vocabs.length) throw new Error("Bài học này chưa có từ vựng để luyện viết.");
          setActiveWrite({ vocabs, taskId: task.id, mode: task.kind === "recall" ? "recall" : "handwriting" });
        } else {
          const vocabs = await api.get<VocabularyOut[]>("/vocabularies?limit=30");
          if (!vocabs.length) throw new Error("Chưa có từ vựng nào để luyện.");
          setActiveWrite({ vocabs, taskId: task.id, mode: task.kind === "recall" ? "recall" : "handwriting" });
        }
      } catch (e) {
        setTaskStartError((e as Error).message);
      }
    },
    [],
  );

  const startQuiz = useCallback(async (lessonId: string | null) => {
    setTaskStartError(null);
    try {
      const data = lessonId
        ? await api.get<{ questions: QuizQuestion[] }>(`/quiz/lesson/${lessonId}`)
        : await api.get<{ questions: QuizQuestion[] }>("/quiz/review");
      if (!data.questions.length) throw new Error("Chưa đủ nội dung để tạo câu hỏi. Hãy thêm bài học trước.");
      setActiveQuiz({ questions: data.questions, title: lessonId ? "Quiz bài học" : "Quiz ôn tập" });
    } catch (e) {
      setTaskStartError((e as Error).message);
    }
  }, []);

  const startWrite = useCallback(async () => {
    setTaskStartError(null);
    try {
      const vocabs = await api.get<VocabularyOut[]>("/vocabularies?limit=20");
      if (!vocabs.length) throw new Error("Chưa có từ vựng nào. Hãy tạo bài học trước.");
      setActiveWrite({ vocabs, mode: "handwriting" });
    } catch (e) {
      setTaskStartError((e as Error).message);
    }
  }, []);

  const startListen = useCallback(async () => {
    setTaskStartError(null);
    try {
      const data = await api.get<{ questions: QuizQuestion[] }>("/quiz/review");
      const listenQs = data.questions.filter((q) => q.type === "listen");
      if (!listenQs.length) throw new Error("Chưa có nội dung nghe phù hợp.");
      setActiveListen({ questions: listenQs });
    } catch (e) {
      setTaskStartError((e as Error).message);
    }
  }, []);

  const finishQuiz = useCallback(
    async (correct: number, total: number) => {
      if (activeQuiz?.taskId) {
        await api.patch(`/tasks/${activeQuiz.taskId}/status`, { status: "done", result: { correct, total } });
      }
      setActiveQuiz(null);
    },
    [activeQuiz],
  );

  const finishWrite = useCallback(async () => {
    if (activeWrite?.taskId) {
      await api.patch(`/tasks/${activeWrite.taskId}/status`, { status: "done" });
    }
    setActiveWrite(null);
  }, [activeWrite]);

  const finishListen = useCallback(async (correct: number, total: number) => {
    if (activeListen?.taskId) {
      await api.patch(`/tasks/${activeListen.taskId}/status`, { status: "done", result: { correct, total } });
    }
    setActiveListen(null);
  }, [activeListen]);

  const content = useMemo(() => {
    if (activeQuiz) {
      return <QuizRunner questions={activeQuiz.questions} title={activeQuiz.title} onFinish={finishQuiz} onExit={() => setActiveQuiz(null)} />;
    }
    if (activeWrite) {
      return <HandwritingTrainer vocabs={activeWrite.vocabs} mode={activeWrite.mode} onFinish={finishWrite} onExit={() => setActiveWrite(null)} />;
    }
    if (activeListen) {
      return <ListeningTrainer questions={activeListen.questions} onFinish={finishListen} onExit={() => setActiveListen(null)} />;
    }
    return null;
  }, [activeQuiz, activeWrite, activeListen, finishQuiz, finishWrite, finishListen]);

  if (content) return content;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-neutral-900">Phòng luyện tập</h1>
        <p className="mt-0.5 text-sm text-neutral-500">
          {lessonParam ? "Bài học đã sẵn sàng — chọn nhiệm vụ bên dưới để bắt đầu." : "Hoàn thành nhiệm vụ hằng ngày để giữ tiến độ học tập."}
        </p>
      </div>

      {taskStartError && <ErrorBanner message={taskStartError} onRetry={() => setTaskStartError(null)} />}

      {/* Tab */}
      <div className="flex gap-1 overflow-x-auto rounded-xl border border-neutral-200 bg-white p-1" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => setTab(t.key)}
            className={`flex-1 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              tab === t.key ? "bg-primary-600 text-white" : "text-neutral-600 hover:bg-neutral-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <Card className="px-5 py-5">
        {tab === "tasks" && <TaskList onOpen={openTask} />}

        {tab === "quiz" && (
          <div className="space-y-4">
            <p className="text-sm text-neutral-600">
              Làm bài trắc nghiệm theo tình huống: chọn nghĩa đúng, điền từ vào câu, chọn trợ từ. Mọi câu hỏi đều dựa trên từ vựng và ngữ pháp bạn đã thêm.
            </p>
            <QuizLessonPicker onStart={startQuiz} />
          </div>
        )}

        {tab === "write" && (
          <div className="space-y-4">
            <p className="text-sm text-neutral-600">
              Viết vào vở thật: nhìn gợi ý, tự viết từ tiếng Hàn ra vở rồi mới mở đáp án để so sánh và tự đánh giá mức nhớ.
            </p>
            <Button size="lg" onClick={() => void startWrite()}>
              Bắt đầu luyện viết
            </Button>
          </div>
        )}

        {tab === "listen" && (
          <div className="space-y-4">
            <p className="text-sm text-neutral-600">
              Nghe âm thanh tiếng Hàn rồi chọn nghĩa đúng. Cần trình duyệt hỗ trợ đọc giọng nói (Chrome, Edge, Safari đều hỗ trợ).
            </p>
            <Button size="lg" onClick={() => void startListen()}>
              Bắt đầu luyện nghe
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}

function QuizLessonPicker({ onStart }: { onStart: (lessonId: string | null) => void }) {
  const [lessons, setLessons] = useState<{ id: string; title: string }[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<{ id: string; title: string; status: string }[]>("/lessons?status=confirmed")
      .then(setLessons)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <div className="space-y-3">
      {error && <ErrorBanner message={error} />}
      <ul className="space-y-2">
        {lessons.map((l) => (
          <li key={l.id}>
            <Button variant="secondary" className="w-full justify-start" onClick={() => onStart(l.id)}>
              {l.title}
            </Button>
          </li>
        ))}
      </ul>
      {lessons.length === 0 && !error && (
        <p className="text-sm text-neutral-500">Chưa có bài học nào đã xác nhận. Bạn vẫn có thể làm quiz ôn tập từ toàn bộ từ vựng.</p>
      )}
      <Button variant="ghost" onClick={() => onStart(null)}>
        Làm quiz ôn tập (tất cả từ vựng)
      </Button>
    </div>
  );
}
