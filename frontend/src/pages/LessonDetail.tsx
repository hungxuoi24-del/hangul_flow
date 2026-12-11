/** Trang chi tiết bài học — từ vựng, ngữ pháp, nhiệm vụ thuộc bài. */
import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, type GrammarOut, type LessonOut, type TaskOut, type VocabularyOut } from "../lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, Spinner } from "../components/ui";
import { SuccessBanner } from "../components/ui";
import { Section, TASK_KIND_LABELS, formatDateVi, speakKorean, speechSupported } from "../lib/utils";

export default function LessonDetail() {
  const { id } = useParams<{ id: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const justCreated = Boolean((location.state as { justCreated?: boolean } | null)?.justCreated);

  const [lesson, setLesson] = useState<LessonOut | null>(null);
  const [vocabs, setVocabs] = useState<VocabularyOut[]>([]);
  const [grammars, setGrammars] = useState<GrammarOut[]>([]);
  const [tasks, setTasks] = useState<TaskOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const [l, v, g, t] = await Promise.all([
        api.get<LessonOut>(`/lessons/${id}`),
        api.get<VocabularyOut[]>(`/lessons/${id}/vocabularies`),
        api.get<GrammarOut[]>(`/lessons/${id}/grammar`),
        api.get<TaskOut[]>(`/lessons/${id}/tasks`),
      ]);
      setLesson(l);
      setVocabs(v);
      setGrammars(g);
      setTasks(t);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const confirmLesson = async () => {
    if (!lesson) return;
    setConfirming(true);
    try {
      await api.patch<LessonOut>(`/lessons/${lesson.id}`, { status: "confirmed" });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setConfirming(false);
    }
  };

  if (loading) return <Spinner />;
  if (error && !lesson) return <ErrorBanner message={error} onRetry={load} />;
  if (!lesson) return null;

  return (
    <div className="space-y-4">
      {justCreated && <SuccessBanner message="Đã lưu bài học! Hệ thống đã sinh nhiệm vụ luyện tập cho bạn." />}

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link to="/lessons" className="text-sm text-primary-700 hover:underline">
            ← Tất cả bài học
          </Link>
          <h1 className="mt-1 text-xl font-bold text-neutral-900">{lesson.title}</h1>
          <p className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-neutral-500">
            {formatDateVi(lesson.lesson_date)}
            <Badge tone={lesson.status === "confirmed" ? "success" : "warning"}>
              {lesson.status === "confirmed" ? "Đã xác nhận" : "Bản nháp"}
            </Badge>
          </p>
        </div>
        <div className="flex gap-2">
          {lesson.status !== "confirmed" && (
            <Button onClick={confirmLesson} disabled={confirming}>
              {confirming ? "Đang xử lý..." : "Xác nhận bài học"}
            </Button>
          )}
          {lesson.status === "confirmed" && (vocabs.length > 0 || grammars.length > 0) && (
            <Button onClick={() => navigate(`/practice?lesson=${lesson.id}`)}>Học bài này</Button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {lesson.class_note && (
        <Card className="px-5 py-4">
          <h2 className="text-sm font-semibold text-neutral-700">Ghi chú trên lớp</h2>
          <p className="mt-1 whitespace-pre-wrap text-sm text-neutral-600">{lesson.class_note}</p>
        </Card>
      )}

      {/* Từ vựng */}
      <Section title={`Từ vựng (${vocabs.length})`}>
        {vocabs.length === 0 ? (
          <p className="py-4 text-center text-sm text-neutral-400">Bài học chưa có từ vựng.</p>
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {vocabs.map((v) => (
              <li key={v.id} className="rounded-lg border border-neutral-100 bg-neutral-50/60 px-4 py-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="lang-ko text-lg font-bold text-neutral-900">{v.korean}</span>
                  {speechSupported() && (
                    <button
                      onClick={() => speakKorean(v.korean)}
                      className="rounded-full p-1.5 text-primary-600 hover:bg-primary-50"
                      aria-label={`Phát âm ${v.korean}`}
                      title="Nghe phát âm"
                    >
                      <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
                      </svg>
                    </button>
                  )}
                </div>
                <div className="mt-0.5 text-sm text-neutral-800">{v.vietnamese}</div>
                <div className="mt-1 flex flex-wrap gap-1.5 text-xs text-neutral-500">
                  {v.pos && <span className="rounded bg-neutral-200/70 px-1.5 py-0.5">{v.pos}</span>}
                  {v.pronunciation && <span>Đọc: {v.pronunciation}</span>}
                </div>
                {v.example_ko && (
                  <div className="mt-2 border-t border-neutral-200/70 pt-2">
                    <div className="lang-ko text-sm text-neutral-700">{v.example_ko}</div>
                    <div className="text-xs text-neutral-500">{v.example_vi}</div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      {/* Ngữ pháp */}
      <Section title={`Ngữ pháp (${grammars.length})`}>
        {grammars.length === 0 ? (
          <p className="py-4 text-center text-sm text-neutral-400">Bài học chưa có điểm ngữ pháp nào.</p>
        ) : (
          <ul className="space-y-3">
            {grammars.map((g) => (
              <li key={g.id} className="rounded-lg border border-neutral-100 bg-neutral-50/60 px-4 py-3">
                <div className="lang-ko text-base font-bold text-primary-800">{g.structure}</div>
                <div className="mt-1 text-sm text-neutral-800">{g.meaning}</div>
                {g.usage && <p className="mt-1.5 text-sm text-neutral-600">{g.usage}</p>}
                {g.conjugation && (
                  <p className="mt-1.5 text-sm text-neutral-600">
                    <span className="font-medium">Kết hợp: </span>
                    {g.conjugation}
                  </p>
                )}
                {g.examples && g.examples.length > 0 && (
                  <ul className="mt-2 space-y-1 border-t border-neutral-200/70 pt-2">
                    {g.examples.map((ex, i) => (
                      <li key={i}>
                        <div className="lang-ko text-sm text-neutral-700">{ex.ko}</div>
                        <div className="text-xs text-neutral-500">{ex.vi}</div>
                      </li>
                    ))}
                  </ul>
                )}
                {g.comparison && (
                  <p className="mt-2 text-xs text-amber-700">⚠️ Dễ nhầm: {g.comparison}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      {/* Nhiệm vụ của bài */}
      <Section title={`Nhiệm vụ của bài này (${tasks.length})`}>
        {tasks.length === 0 ? (
          <EmptyState
            icon="🗒️"
            title="Chưa có nhiệm vụ"
            description="Nhiệm vụ được sinh ra sau khi bạn xác nhận bài học."
          />
        ) : (
          <ul className="space-y-2">
            {tasks.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-3 rounded-lg border border-neutral-100 px-4 py-2.5">
                <div className="min-w-0">
                  <div className="text-sm font-medium text-neutral-900">{t.title}</div>
                  <div className="text-xs text-neutral-500">
                    {TASK_KIND_LABELS[t.kind] ?? t.kind} • {t.estimated_minutes} phút
                  </div>
                </div>
                <Badge tone={t.status === "done" ? "success" : t.status === "pending" ? "neutral" : "primary"}>
                  {t.status === "done" ? "Hoàn thành" : t.status === "pending" ? "Chờ làm" : t.status === "in_progress" ? "Đang làm" : "Đã bỏ qua"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
