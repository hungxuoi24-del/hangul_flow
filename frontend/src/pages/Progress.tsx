/** Trang Tiến độ học tập — biểu đồ và chỉ số tính từ dữ liệu thật (practice_logs).
 *
 * Chỉ số không đủ dữ liệu sẽ được ẩn, không hiển thị số 0 giả.
 */
import { useCallback, useEffect, useState } from "react";
import { api, type ProgressOut } from "../lib/api";
import { Card, EmptyState, ErrorBanner, ProgressBar, Spinner, StatTile } from "../components/ui";

function AccuracyRow({ label, value }: { label: string; value: number | null }) {
  if (value === null) return null; // không đủ dữ liệu → ẩn
  return (
    <div className="py-1.5">
      <ProgressBar value={value} max={100} label={`${label}: ${value}%`} />
    </div>
  );
}

export default function Progress() {
  const [data, setData] = useState<ProgressOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .get<ProgressOut>("/progress")
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const hasAnyData = data.total_practices > 0 || data.total_vocab > 0;
  const maxWeek = Math.max(1, ...data.weekly_practices.map((d) => d.count));
  const DAY_NAMES = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-neutral-900">Tiến độ học tập</h1>
        <p className="mt-0.5 text-sm text-neutral-500">Mọi số liệu đều tính từ kết quả luyện tập thực tế của bạn</p>
      </div>

      {!hasAnyData ? (
        <Card>
          <EmptyState
            icon="📈"
            title="Chưa có dữ liệu tiến độ"
            description="Hoàn thành các nhiệm vụ luyện tập để hệ thống bắt đầu đo lường khả năng ghi nhớ, độ chính xác và tiến bộ của bạn."
          />
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatTile label="Từ vựng đang học" value={data.total_vocab} hint={`${data.vocab_learned} từ đã luyện`} />
            <StatTile label="Đã thành thạo" value={data.vocab_mastered} tone="success" hint="Qua nhiều lần ôn đúng" />
            <StatTile label="Ngữ pháp đang học" value={data.total_grammar} hint={`${data.grammar_practiced} đã luyện`} />
            <StatTile label="Tổng lượt luyện" value={data.total_practices} tone="primary" hint={`${data.total_reviews} lần ôn theo lịch`} />
          </div>

          {/* Biểu đồ 7 ngày */}
          <Card className="px-5 py-4">
            <h2 className="font-semibold text-neutral-900">Lượt luyện 7 ngày qua</h2>
            <div className="mt-4" role="img" aria-label={`Biểu đồ cột số lượt luyện 7 ngày qua, tổng ${data.total_practices} lượt`}>
              <div className="flex h-32 items-end gap-2">
                {data.weekly_practices.map((d) => {
                  const day = new Date(d.date + "T00:00:00");
                  const name = DAY_NAMES[(day.getDay() + 6) % 7];
                  // Chiều cao pixel tường minh — phần trăm trong flex lồng nhau không đáng tin
                  const px = d.count === 0 ? 4 : Math.max(8, Math.round((d.count / maxWeek) * 112));
                  return (
                    <div key={d.date} className="flex flex-1 flex-col items-center">
                      <div className="flex h-32 w-full items-end">
                        <div
                          className={`w-full rounded-t-md transition-all ${d.count > 0 ? "bg-primary-500" : "bg-neutral-100"}`}
                          style={{ height: `${px}px` }}
                          title={`${d.date}: ${d.count} lượt`}
                        />
                      </div>
                      <span className="mt-1 text-[11px] text-neutral-400">{name}</span>
                    </div>
                  );
                })}
              </div>
            </div>
            {data.total_practices === 0 && (
              <p className="mt-2 text-center text-xs text-neutral-400">Chưa có lượt luyện nào — hãy bắt đầu ở Phòng luyện tập.</p>
            )}
          </Card>

          <div className="grid gap-5 lg:grid-cols-2">
            {/* Khả năng theo từng kỹ năng */}
            <Card className="px-5 py-4">
              <h2 className="font-semibold text-neutral-900">Độ chính xác theo kỹ năng</h2>
              <p className="mt-0.5 text-xs text-neutral-400">Chỉ hiển thị kỹ năng bạn đã luyện đủ dữ liệu</p>
              <div className="mt-3">
                <AccuracyRow label="Nhận diện từ" value={data.recognition_accuracy} />
                <AccuracyRow label="Tự nhớ lại" value={data.recall_accuracy} />
                <AccuracyRow label="Viết đúng" value={data.write_accuracy} />
                <AccuracyRow label="Nghe hiểu" value={data.listening_accuracy} />
                <AccuracyRow label="Dùng trong câu" value={data.use_accuracy} />
              </div>
              {data.recognition_accuracy === null && data.recall_accuracy === null && data.write_accuracy === null && data.listening_accuracy === null && (
                <p className="py-3 text-center text-sm text-neutral-400">Chưa đủ dữ liệu — hãy làm vài bài luyện tập đầu tiên.</p>
              )}
            </Card>

            {/* Điểm yếu */}
            <Card className="px-5 py-4">
              <h2 className="font-semibold text-neutral-900">Điểm yếu cần khắc phục</h2>
              {data.weak_items.length === 0 ? (
                <p className="mt-3 text-sm text-neutral-400">
                  Chưa phát hiện điểm yếu nào (nội dung bạn trả lời sai từ 2 lần trở lên sẽ xuất hiện tại đây).
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {data.weak_items.map((w) => (
                    <li key={`${w.type}-${w.id}`} className="flex items-center justify-between gap-3 rounded-lg bg-red-50/60 px-3.5 py-2.5">
                      <div className="min-w-0">
                        <span className="lang-ko font-medium text-neutral-900">{w.label}</span>
                        <span className="ml-2 text-xs text-neutral-500">{w.meaning}</span>
                      </div>
                      <span className="shrink-0 text-xs font-medium text-red-600">sai {w.times_wrong} lần</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          {/* Thời gian học */}
          {data.total_study_minutes > 0 && (
            <Card className="px-5 py-4">
              <h2 className="font-semibold text-neutral-900">Thời gian học ghi nhận được</h2>
              <p className="mt-1 text-sm text-neutral-600">
                Khoảng <strong>{data.total_study_minutes}</strong> phút (tính từ thời gian phản hồi các bài luyện tập).
              </p>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
