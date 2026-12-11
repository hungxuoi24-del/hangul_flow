/** Trang Ôn tập — nội dung đến hạn hôm nay, quá hạn, đã nhớ tốt, lịch sử ôn. */
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ReviewDueOut } from "../lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, Spinner, StatTile } from "../components/ui";
import { REVIEW_STATE_LABELS, formatDateVi, speakKorean } from "../lib/utils";

interface ReviewHistoryItem {
  id: string;
  item: string | null;
  exercise_type: string;
  is_correct: boolean;
  rating: number | null;
  created_at: string;
}

export default function Review() {
  const [due, setDue] = useState<ReviewDueOut[]>([]);
  const [history, setHistory] = useState<ReviewHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    Promise.all([api.get<ReviewDueOut[]>("/review/due"), api.get<ReviewHistoryItem[]>("/review/history")])
      .then(([d, h]) => {
        setDue(d);
        setHistory(h);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  const overdue = due.filter((d) => d.is_overdue);
  const today = due.filter((d) => !d.is_overdue);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-neutral-900">Ôn tập</h1>
          <p className="mt-0.5 text-sm text-neutral-500">Lịch ôn cách quáng — ôn đúng lúc sắp quên để nhớ lâu hơn</p>
        </div>
        {due.length > 0 && (
          <Button size="lg" onClick={() => navigate("/practice")}>
            Bắt đầu ôn {due.length} nội dung
          </Button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label="Đến hạn hôm nay" value={today.length} tone="primary" />
        <StatTile label="Quá hạn ôn" value={overdue.length} tone={overdue.length > 0 ? "warning" : "default"} />
        <StatTile label="Thường trả lời sai" value={due.filter((d) => d.times_wrong >= 2).length} tone={due.some((d) => d.times_wrong >= 2) ? "warning" : "default"} />
        <StatTile label="Đã nhớ tốt" value={due.filter((d) => d.state === "mastered").length} tone="success" />
      </div>

      {due.length === 0 ? (
        <Card>
          <EmptyState
            icon="🌱"
            title="Không có nội dung nào cần ôn hôm nay"
            description="Tuyệt vời! Nội dung ôn tập sẽ xuất hiện khi sắp đến thời điểm bạn dễ quên. Hãy học bài mới để tiếp tục."
            action={<Button variant="secondary" onClick={() => navigate("/lessons/new")}>Tải bài học mới</Button>}
          />
        </Card>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card className="px-5 py-4">
            <h2 className="font-semibold text-neutral-900">Cần ôn hôm nay ({due.length})</h2>
            <ul className="mt-3 space-y-2">
              {due.map((d) => {
                const isVocab = d.vocabulary !== null;
                const label = isVocab ? d.vocabulary!.korean : d.grammar!.structure;
                const meaning = isVocab ? d.vocabulary!.vietnamese : d.grammar!.meaning;
                return (
                  <li key={`${d.vocabulary?.id ?? d.grammar?.id}`} className="flex items-center justify-between gap-3 rounded-lg border border-neutral-100 px-3.5 py-2.5">
                    <div className="min-w-0">
                      <div className="lang-ko truncate font-medium text-neutral-900">{label}</div>
                      <div className="truncate text-xs text-neutral-500">{meaning}</div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {d.times_wrong >= 2 && <Badge tone="danger">sai {d.times_wrong} lần</Badge>}
                      {d.is_overdue && <Badge tone="warning">quá hạn</Badge>}
                      <Badge tone={d.state === "mastered" ? "success" : "primary"}>{REVIEW_STATE_LABELS[d.state] ?? d.state}</Badge>
                      {isVocab && (
                        <button onClick={() => speakKorean(d.vocabulary!.korean)} className="rounded-full p-1 text-primary-600 hover:bg-primary-50" aria-label="Nghe">
                          🔊
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </Card>

          <div className="space-y-5">
            <Card className="px-5 py-4">
              <h2 className="font-semibold text-neutral-900">Cách lịch ôn hoạt động</h2>
              <ul className="mt-2 space-y-1.5 text-sm text-neutral-600">
                <li>• Trả lời đúng → khoảng cách ôn tăng dần (1 → 6 → 13 → 27 ngày...)</li>
                <li>• Trả lời sai hoặc quên → quay lại ôn sớm hơn trong 1 ngày</li>
                <li>• Nghỉ vài ngày không xóa tiến độ — nội dung chỉ chuyển sang "quá hạn"</li>
                <li>• Nội dung bạn hay sai sẽ được ưu tiên xuất hiện trước</li>
              </ul>
            </Card>

            <Card className="px-5 py-4">
              <h2 className="font-semibold text-neutral-900">Lịch sử ôn gần đây</h2>
              {history.length === 0 ? (
                <p className="mt-2 text-sm text-neutral-400">Chưa có lần ôn nào được ghi nhận.</p>
              ) : (
                <ul className="mt-2 space-y-1.5">
                  {history.map((h) => (
                    <li key={h.id} className="flex items-center gap-2.5 text-sm">
                      <span className={`h-2 w-2 shrink-0 rounded-full ${h.is_correct ? "bg-emerald-500" : "bg-red-400"}`} aria-hidden="true" />
                      <span className="lang-ko font-medium text-neutral-800">{h.item ?? "—"}</span>
                      <span className="text-xs text-neutral-400">{formatDateVi(h.created_at.slice(0, 10))}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
