/** Trang Bài học của tôi — danh sách, tìm kiếm, lọc, tạo mới. */
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type LessonOut } from "../lib/api";
import { Badge, Button, EmptyState, ErrorBanner, Input, Select, Spinner } from "../components/ui";
import { formatDateVi } from "../lib/utils";

export default function Lessons() {
  const [lessons, setLessons] = useState<LessonOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    api
      .get<LessonOut[]>(`/lessons?${params.toString()}`)
      .then(setLessons)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [q, status]);

  useEffect(() => {
    const t = setTimeout(load, q ? 300 : 0); // debounce khi gõ tìm kiếm
    return () => clearTimeout(t);
  }, [load, q]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-neutral-900">Bài học của tôi</h1>
          <p className="mt-0.5 text-sm text-neutral-500">Quản lý các bài học trên lớp của bạn</p>
        </div>
        <Button onClick={() => navigate("/lessons/new")}>Tạo bài học mới</Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          placeholder="Tìm theo tên bài học hoặc ghi chú..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Tìm kiếm bài học"
        />
        <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Lọc theo trạng thái" className="sm:w-44">
          <option value="">Tất cả trạng thái</option>
          <option value="confirmed">Đã xác nhận</option>
          <option value="draft">Bản nháp</option>
        </Select>
      </div>

      {loading ? (
        <Spinner />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : lessons.length === 0 ? (
        <div className="rounded-xl border border-neutral-200 bg-white">
          <EmptyState
            icon="📖"
            title={q || status ? "Không tìm thấy bài học phù hợp" : "Chưa có bài học nào"}
            description={
              q || status
                ? "Thử đổi từ khóa hoặc xóa bộ lọc."
                : "Tạo bài học đầu tiên bằng cách chụp ảnh trang sách tiếng Hàn hoặc nhập thủ công."
            }
            action={
              !q && !status ? (
                <Button onClick={() => navigate("/lessons/new")}>Tạo bài học đầu tiên</Button>
              ) : undefined
            }
          />
        </div>
      ) : (
        <ul className="space-y-3">
          {lessons.map((l) => (
            <li key={l.id}>
              <Link
                to={`/lessons/${l.id}`}
                className="block rounded-xl border border-neutral-200 bg-white px-5 py-4 shadow-card transition-shadow hover:shadow-lifted"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h2 className="font-semibold text-neutral-900">{l.title}</h2>
                    <p className="mt-0.5 text-sm text-neutral-500">
                      {formatDateVi(l.lesson_date)} • {l.vocabulary_count} từ vựng • {l.grammar_count} ngữ pháp
                    </p>
                    {l.class_note && <p className="mt-1.5 line-clamp-2 text-sm text-neutral-600">{l.class_note}</p>}
                  </div>
                  <div className="flex items-center gap-2">
                    {l.source_type === "ocr" && <Badge tone="primary">Từ ảnh</Badge>}
                    <Badge tone={l.status === "confirmed" ? "success" : "warning"}>
                      {l.status === "confirmed" ? "Đã xác nhận" : "Bản nháp"}
                    </Badge>
                  </div>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
