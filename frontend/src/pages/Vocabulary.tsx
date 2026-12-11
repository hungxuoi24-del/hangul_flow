/** Trang Từ vựng — danh sách, tìm kiếm, lọc, yêu thích, thêm/sửa/xóa. */
import { useCallback, useEffect, useState } from "react";
import { api, type VocabularyOut } from "../lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, Input, Label, Modal, Select, Spinner } from "../components/ui";
import { speakKorean } from "../lib/utils";

interface VocabForm {
  korean: string;
  vietnamese: string;
  pos: string;
  pronunciation: string;
  example_ko: string;
  example_vi: string;
  note: string;
}

const EMPTY_FORM: VocabForm = { korean: "", vietnamese: "", pos: "danh từ", pronunciation: "", example_ko: "", example_vi: "", note: "" };

export default function Vocabulary() {
  const [items, setItems] = useState<VocabularyOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<VocabularyOut | null>(null);
  const [form, setForm] = useState<VocabForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (favoriteOnly) params.set("favorite", "true");
    api
      .get<VocabularyOut[]>(`/vocabularies?${params.toString()}`)
      .then(setItems)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [q, favoriteOnly]);

  useEffect(() => {
    const t = setTimeout(load, q ? 300 : 0);
    return () => clearTimeout(t);
  }, [load, q]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setShowForm(true);
  };

  const openEdit = (v: VocabularyOut) => {
    setEditing(v);
    setForm({
      korean: v.korean,
      vietnamese: v.vietnamese,
      pos: v.pos ?? "",
      pronunciation: v.pronunciation ?? "",
      example_ko: v.example_ko ?? "",
      example_vi: v.example_vi ?? "",
      note: v.note ?? "",
    });
    setFormError(null);
    setShowForm(true);
  };

  const save = async () => {
    setFormError(null);
    if (!form.korean.trim() || !form.vietnamese.trim()) {
      setFormError("Vui lòng nhập cả từ tiếng Hàn và nghĩa tiếng Việt.");
      return;
    }
    setSaving(true);
    try {
      if (editing) {
        await api.patch<VocabularyOut>(`/vocabularies/${editing.id}`, form);
      } else {
        await api.post<VocabularyOut>("/vocabularies", form);
      }
      setShowForm(false);
      load();
    } catch (e) {
      setFormError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const toggleFavorite = async (v: VocabularyOut) => {
    await api.patch<VocabularyOut>(`/vocabularies/${v.id}`, { is_favorite: !v.is_favorite });
    load();
  };

  const remove = async (v: VocabularyOut) => {
    if (!window.confirm(`Xóa từ "${v.korean} — ${v.vietnamese}" khỏi sổ từ vựng?`)) return;
    await api.delete(`/vocabularies/${v.id}`);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-neutral-900">Từ vựng của tôi</h1>
          <p className="mt-0.5 text-sm text-neutral-500">{items.length} từ trong sổ từ vựng</p>
        </div>
        <Button onClick={openCreate}>Thêm từ mới</Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Input placeholder="Tìm theo tiếng Hàn hoặc nghĩa tiếng Việt..." value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm từ vựng" />
        <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-700 sm:w-48">
          <input type="checkbox" checked={favoriteOnly} onChange={(e) => setFavoriteOnly(e.target.checked)} className="h-4 w-4 accent-primary-600" />
          Chỉ từ đánh dấu ☆
        </label>
      </div>

      {loading ? (
        <Spinner />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : items.length === 0 ? (
        <Card>
          <EmptyState
            icon="🗂️"
            title={q || favoriteOnly ? "Không tìm thấy từ nào" : "Sổ từ vựng đang trống"}
            description={q || favoriteOnly ? "Thử đổi từ khóa hoặc bỏ bộ lọc." : "Từ vựng sẽ xuất hiện khi bạn tạo bài học, hoặc thêm trực tiếp tại đây."}
            action={!q && !favoriteOnly ? <Button onClick={openCreate}>Thêm từ đầu tiên</Button> : undefined}
          />
        </Card>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((v) => (
            <Card key={v.id} className="flex flex-col px-4 py-3.5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="lang-ko truncate text-lg font-bold text-neutral-900">{v.korean}</div>
                  <div className="text-sm text-neutral-700">{v.vietnamese}</div>
                </div>
                <button
                  onClick={() => void toggleFavorite(v)}
                  className={`shrink-0 rounded-full p-1 text-lg leading-none ${v.is_favorite ? "text-amber-500" : "text-neutral-300 hover:text-neutral-400"}`}
                  aria-label={v.is_favorite ? "Bỏ đánh dấu yêu thích" : "Đánh dấu yêu thích"}
                >
                  {v.is_favorite ? "★" : "☆"}
                </button>
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1.5 text-xs text-neutral-500">
                {v.pos && <span className="rounded bg-neutral-100 px-1.5 py-0.5">{v.pos}</span>}
                {v.pronunciation && <span>Đọc: {v.pronunciation}</span>}
                {v.from_ocr && <Badge tone="primary">Từ bài học</Badge>}
              </div>
              {v.example_ko && (
                <div className="mt-2 border-t border-neutral-100 pt-2">
                  <div className="lang-ko line-clamp-2 text-sm text-neutral-700">{v.example_ko}</div>
                  <div className="line-clamp-1 text-xs text-neutral-400">{v.example_vi}</div>
                </div>
              )}
              <div className="mt-auto flex items-center gap-1 pt-3">
                <Button size="sm" variant="ghost" onClick={() => speakKorean(v.korean)} disabled={!("speechSynthesis" in window)} title="Nghe phát âm">
                  🔊 Nghe
                </Button>
                <Button size="sm" variant="secondary" onClick={() => openEdit(v)}>
                  Sửa
                </Button>
                <Button size="sm" variant="danger" onClick={() => void remove(v)}>
                  Xóa
                </Button>
              </div>
            </Card>
          ))}
        </ul>
      )}

      {/* Biểu mẫu thêm/sửa */}
      <Modal open={showForm} onClose={() => setShowForm(false)} title={editing ? "Sửa từ vựng" : "Thêm từ mới"} wide>
        <div className="space-y-3">
          {formError && <ErrorBanner message={formError} />}
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label htmlFor="v-korean">Từ tiếng Hàn *</Label>
              <Input id="v-korean" className="lang-ko" value={form.korean} onChange={(e) => setForm({ ...form, korean: e.target.value })} placeholder="예: 의자" />
            </div>
            <div>
              <Label htmlFor="v-viet">Nghĩa tiếng Việt *</Label>
              <Input id="v-viet" value={form.vietnamese} onChange={(e) => setForm({ ...form, vietnamese: e.target.value })} placeholder="Ví dụ: cái ghế" />
            </div>
            <div>
              <Label htmlFor="v-pos">Từ loại</Label>
              <Select id="v-pos" value={form.pos} onChange={(e) => setForm({ ...form, pos: e.target.value })}>
                <option value="danh từ">danh từ</option>
                <option value="động từ">động từ</option>
                <option value="tính từ">tính từ</option>
                <option value="trạng từ">trạng từ</option>
                <option value="đại từ">đại từ</option>
                <option value="trợ từ">trợ từ</option>
                <option value="số từ">số từ</option>
                <option value="thán từ">thán từ</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="v-pron">Cách đọc</Label>
              <Input id="v-pron" value={form.pronunciation} onChange={(e) => setForm({ ...form, pronunciation: e.target.value })} placeholder="Ví dụ: ủi-sa" />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label htmlFor="v-exko">Câu ví dụ tiếng Hàn</Label>
              <Input id="v-exko" className="lang-ko" value={form.example_ko} onChange={(e) => setForm({ ...form, example_ko: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="v-exvi">Dịch câu ví dụ</Label>
              <Input id="v-exvi" value={form.example_vi} onChange={(e) => setForm({ ...form, example_vi: e.target.value })} />
            </div>
          </div>
          <div>
            <Label htmlFor="v-note">Ghi chú cách dùng</Label>
            <Input id="v-note" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={() => setShowForm(false)}>Hủy</Button>
            <Button onClick={save} disabled={saving}>{saving ? "Đang lưu..." : "Lưu từ vựng"}</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
