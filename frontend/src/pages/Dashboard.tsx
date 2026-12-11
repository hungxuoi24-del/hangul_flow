/** Trang Tổng quan — toàn bộ số liệu lấy từ /api/v1/dashboard. */
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type DashboardOut } from "../lib/api";
import { Badge, Button, Card, ErrorBanner, EmptyState, Spinner, StatTile } from "../components/ui";
import { Section, TASK_KIND_LABELS, EXERCISE_TYPE_LABELS, formatDateTimeVi } from "../lib/utils";

const GREETING_PERIOD = () => {
  const h = new Date().getHours();
  if (h < 11) return "Chào buổi sáng";
  if (h < 14) return "Chào buổi trưa";
  if (h < 18) return "Chào buổi chiều";
  return "Chào buổi tối";
};

export default function Dashboard() {
  const [data, setData] = useState<DashboardOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .get<DashboardOut>("/dashboard")
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const doneCount = data.tasks_today.length;

  return (
    <div className="space-y-5">
      {/* Lời chào */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-neutral-900 lg:text-2xl">
            {GREETING_PERIOD()}
            {data.greeting_name && data.greeting_name !== "người học" ? ` ${data.greeting_name}` : ""}! Hôm nay bạn muốn học gì?
          </h1>
          <p className="mt-1 text-sm text-neutral-500">
            {data.has_data
              ? `Tuần này bạn đã luyện ${data.week_practices} lượt. Cứ duy trì đều đặn nhé!`
              : "Hãy tạo bài học đầu tiên để bắt đầu hành trình tiếng Hàn."}
          </p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => navigate("/lessons/new")}>Tải bài học mới</Button>
          {data.tasks_today.length > 0 && (
            <Button variant="primary" onClick={() => navigate("/practice")}>
              Bắt đầu học hôm nay
            </Button>
          )}
        </div>
      </div>

      {!data.has_data ? (
        <Card className="px-6 py-10">
          <EmptyState
            icon="가나다"
            title="Chào mừng bạn đến với HANGUL FLOW!"
            description="Bắt đầu bằng cách tạo bài học đầu tiên: chụp ảnh trang sách tiếng Hàn của bạn hoặc nhập thủ công. Hệ thống sẽ tự sinh nhiệm vụ luyện tập hằng ngày cho bạn."
            action={
              <Button size="lg" onClick={() => navigate("/lessons/new")}>
                Tạo bài học đầu tiên
              </Button>
            }
          />
        </Card>
      ) : (
        <>
          {/* Số liệu tổng quan */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatTile label="Nhiệm vụ hôm nay" value={doneCount} tone="primary" hint={`${data.estimated_minutes_today} phút dự kiến`} />
            <StatTile label="Đến hạn ôn tập" value={data.due_review_count} tone={data.due_review_count > 0 ? "warning" : "default"} hint={data.due_review_count > 0 ? "Nên ôn ngay hôm nay" : "Không có gì đến hạn"} />
            <StatTile label="Từ vựng đang học" value={data.vocab_count} hint={`${data.grammar_count} điểm ngữ pháp`} />
            <StatTile label="Lượt luyện tuần này" value={data.week_practices} tone="success" hint="Tổng 7 ngày qua" />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            {/* Nhiệm vụ hôm nay */}
            <Section
              title="Nhiệm vụ hôm nay"
              subtitle={`${doneCount} nhiệm vụ • khoảng ${data.estimated_minutes_today} phút`}
              action={
                <Link to="/practice" className="text-sm font-medium text-primary-700 hover:underline">
                  Xem tất cả
                </Link>
              }
            >
              {data.tasks_today.length === 0 ? (
                <EmptyState
                  icon="✅"
                  title="Bạn đã hoàn thành nhiệm vụ hôm nay!"
                  description="Tuyệt vời. Hãy quay lại ngày mai để tiếp tục, hoặc tạo bài học mới ngay bây giờ."
                  action={<Button variant="secondary" onClick={() => navigate("/lessons/new")}>Tải bài học mới</Button>}
                />
              ) : (
                <ul className="space-y-2.5">
                  {data.tasks_today.map((t) => (
                    <li key={t.id} className="flex items-start gap-3 rounded-lg border border-neutral-100 bg-neutral-50/60 px-3.5 py-3">
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary-100 text-xs font-bold text-primary-700">
                        {TASK_KIND_LABELS[t.kind]?.charAt(0) ?? "•"}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-medium text-neutral-900">{t.title}</div>
                        <div className="mt-0.5 text-xs text-neutral-500">
                          {TASK_KIND_LABELS[t.kind] ?? t.kind} • {t.estimated_minutes} phút
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            {/* Bài học gần đây */}
            <Section
              title="Bài học gần đây"
              action={
                <Link to="/lessons" className="text-sm font-medium text-primary-700 hover:underline">
                  Tất cả bài học
                </Link>
              }
            >
              {data.recent_lessons.length === 0 ? (
                <p className="py-6 text-center text-sm text-neutral-400">Chưa có bài học nào.</p>
              ) : (
                <ul className="divide-y divide-neutral-100">
                  {data.recent_lessons.map((l) => (
                    <li key={l.id}>
                      <Link to={`/lessons/${l.id}`} className="flex items-center justify-between gap-3 py-2.5 hover:bg-neutral-50">
                        <div className="min-w-0">
                          <div className="truncate text-sm font-medium text-neutral-900">{l.title}</div>
                          <div className="text-xs text-neutral-500">
                            {l.vocabulary_count} từ • {l.grammar_count} ngữ pháp
                          </div>
                        </div>
                        <Badge tone={l.status === "confirmed" ? "success" : "warning"}>
                          {l.status === "confirmed" ? "Đã xác nhận" : "Bản nháp"}
                        </Badge>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
              {data.in_progress_lesson && (
                <div className="mt-3 rounded-lg border border-primary-100 bg-primary-50/60 px-4 py-3">
                  <div className="text-xs font-medium text-primary-700">Tiếp tục bài đang dở</div>
                  <Link to={`/lessons/${data.in_progress_lesson.id}`} className="mt-0.5 block text-sm font-semibold text-primary-800 hover:underline">
                    {data.in_progress_lesson.title}
                  </Link>
                </div>
              )}
            </Section>
          </div>

          {/* Lịch sử học gần đây */}
          <Section title="Hoạt động gần đây">
            {data.recent_history.length === 0 ? (
              <p className="py-6 text-center text-sm text-neutral-400">Chưa có hoạt động luyện tập nào. Hãy bắt đầu học để xem tiến độ tại đây.</p>
            ) : (
              <ul className="space-y-1.5">
                {data.recent_history.map((h, i) => (
                  <li key={i} className="flex items-center gap-3 text-sm">
                    <span className={`h-2 w-2 shrink-0 rounded-full ${h.is_correct ? "bg-emerald-500" : "bg-red-400"}`} aria-hidden="true" />
                    <span className="lang-ko font-medium text-neutral-900">{h.item ?? "—"}</span>
                    <span className="text-neutral-500">{EXERCISE_TYPE_LABELS[h.exercise_type] ?? h.exercise_type}</span>
                    <span className="ml-auto text-xs text-neutral-400">{formatDateTimeVi(h.created_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </div>
  );
}
