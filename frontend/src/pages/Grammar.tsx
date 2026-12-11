/** Trang Ngữ pháp — danh sách cấu trúc, tìm kiếm, thêm/sửa/xóa. */
import { useCallback, useEffect, useState } from "react";
import { api, type GrammarOut } from "../lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, Input, Label, Modal, Spinner, Textarea } from "../components/ui";
import { speakKorean } from "../lib/utils";

interface GrammarForm {
  structure: string;
  meaning: string;
  usage: string;
  conjugation: string;
  examples: { ko: string; vi: string }[];
  comparison: string;
  common_mistake: string;
}

const EMPTY_FORM: GrammarForm = { structure: "", meaning: "", usage: "", conjugation: "", examples: [{ ko: "", vi: "" }], comparison: "", common_mistake: "" };

export default function Grammar() {
  const [items, setItems] = useState<GrammarOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<GrammarOut | null>(null);
  const [form, setForm] = useState<GrammarForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .get<GrammarOut[]>(`/grammar${q ? `?q=${encodeURIComponent(q)}` : ""}`)
      .then(setItems)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [q]);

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

  const openEdit = (g: GrammarOut) => {
    setEditing(g);
    setForm({
      structure: g.structure,
      meaning: g.meaning,
      usage: g.usage ?? "",
      conjugation: g.conjugation ?? "",
      examples: g.examples?.length ? g.examples : [{ ko: "", vi: "" }],
      comparison: g.comparison ?? "",
      common_mistake: g.common_mistake ?? "",
    });
    setFormError(null);
    setShowForm(true);
  };

  const save = async () => {
    setFormError(null);
    if (!form.structure.trim() || !form.meaning.trim()) {
      setFormError("Vui lòng nhập cấu trúc và ý nghĩa.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...form,
        structure: form.structure.trim(),
        meaning: form.meaning.trim(),
        examples: form.examples.filter((ex) => ex.ko.trim()),
      };
      if (editing) {
        await api.patch<GrammarOut>(`/grammar/${editing.id}`, payload);
      } else {
        await api.post<GrammarOut>("/grammar", payload);
      }
      setShowForm(false);
      load();
    } catch (e) {
      setFormError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const remove = async (g: GrammarOut) => {
    if (!window.confirm(`Xóa cấu trúc "${g.structure}"?`)) return;
    await api.delete(`/grammar/${g.id}`);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-neutral-900">Ngữ pháp</h1>
          <p className="mt-0.5 text-sm text-neutral-500">{items.length} cấu trúc trong sổ tay ngữ pháp</p>
        </div>
        <Button onClick={openCreate}>Thêm cấu trúc mới</Button>
      </div>

      <Input placeholder="Tìm theo cấu trúc hoặc ý nghĩa..." value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm điểm ngữ pháp" />

      {loading ? (
        <Spinner />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : items.length === 0 ? (
        <Card>
          <EmptyState
            icon="📝"
            title={q ? "Không tìm thấy cấu trúc nào" : "Sổ tay ngữ pháp đang trống"}
            description={q ? "Thử từ khóa khác." : "Ngữ pháp sẽ được thêm khi bạn tạo bài học, hoặc thêm trực tiếp tại đây."}
            action={!q ? <Button onClick={openCreate}>Thêm cấu trúc đầu tiên</Button> : undefined}
          />
        </Card>
      ) : (
        <ul className="space-y-3">
          {items.map((g) => {
            const isOpen = expanded === g.id;
            return (
              <Card key={g.id} className="px-5 py-4">
                <button className="flex w-full items-start justify-between gap-3 text-left" onClick={() => setExpanded(isOpen ? null : g.id)} aria-expanded={isOpen}>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="lang-ko text-base font-bold text-primary-800">{g.structure}</span>
                      {g.from_ocr && <Badge tone="primary">Từ bài học</Badge>}
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-sm text-neutral-600">{g.meaning}</p>
                  </div>
                  <span className={`shrink-0 text-neutral-400 transition-transform ${isOpen ? "rotate-180" : ""}`} aria-hidden="true">
                    ▾
                  </span>
                </button>

                {isOpen && (
                  <div className="mt-3 space-y-3 border-t border-neutral-100 pt-3 text-sm">
                    {g.usage && (
                      <div>
                        <div className="font-medium text-neutral-700">Cách sử dụng</div>
                        <p className="mt-0.5 text-neutral-600">{g.usage}</p>
                      </div>
                    )}
                    {g.conjugation && (
                      <div>
                        <div className="font-medium text-neutral-700">Quy tắc kết hợp</div>
                        <p className="mt-0.5 text-neutral-600">{g.conjugation}</p>
                      </div>
                    )}
                    {g.examples && g.examples.length > 0 && (
                      <div>
                        <div className="font-medium text-neutral-700">Ví dụ</div>
                        <ul className="mt-1 space-y-1.5">
                          {g.examples.map((ex, i) => (
                            <li key={i} className="rounded-lg bg-neutral-50 px-3 py-2">
                              <div className="flex items-center justify-between gap-2">
                                <span className="lang-ko text-neutral-800">{ex.ko}</span>
                                <button onClick={() => speakKorean(ex.ko)} className="shrink-0 text-primary-600 hover:text-primary-800" aria-label="Nghe câu ví dụ">
                                  🔊
                                </button>
                              </div>
                              <div className="text-xs text-neutral-500">{ex.vi}</div>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {g.context_note && (
                      <div>
                        <div className="font-medium text-neutral-700">Ngữ cảnh dùng</div>
                        <p className="mt-0.5 text-neutral-600">{g.context_note}</p>
                      </div>
                    )}
                    {g.comparison && (
                      <div className="rounded-lg bg-amber-50 px-3 py-2 text-amber-800">
                        <span className="font-medium">⚠️ So sánh dễ nhầm: </span>
                        {g.comparison}
                      </div>
                    )}
                    {g.common_mistake && (
                      <div className="rounded-lg bg-red-50 px-3 py-2 text-red-700">
                        <span className="font-medium">Lỗi thường mắc: </span>
                        {g.common_mistake}
                      </div>
                    )}
                    <div className="flex gap-2 pt-1">
                      <Button size="sm" variant="secondary" onClick={() => openEdit(g)}>Sửa</Button>
                      <Button size="sm" variant="danger" onClick={() => void remove(g)}>Xóa</Button>
                    </div>
                  </div>
                )}
              </Card>
            );
          })}
        </ul>
      )}

      <Modal open={showForm} onClose={() => setShowForm(false)} title={editing ? "Sửa điểm ngữ pháp" : "Thêm điểm ngữ pháp"} wide>
        <div className="space-y-3">
          {formError && <ErrorBanner message={formError} />}
          <div>
            <Label htmlFor="g-structure">Cấu trúc *</Label>
            <Input id="g-structure" className="lang-ko" value={form.structure} onChange={(e) => setForm({ ...form, structure: e.target.value })} placeholder="Ví dụ: N에 있어요/없어요" />
          </div>
          <div>
            <Label htmlFor="g-meaning">Ý nghĩa (tiếng Việt) *</Label>
            <Input id="g-meaning" value={form.meaning} onChange={(e) => setForm({ ...form, meaning: e.target.value })} placeholder="Ví dụ: có/không có tại một nơi" />
          </div>
          <div>
            <Label htmlFor="g-usage">Cách sử dụng</Label>
            <Textarea id="g-usage" rows={2} value={form.usage} onChange={(e) => setForm({ ...form, usage: e.target.value })} />
          </div>
          <div>
            <Label htmlFor="g-conj">Quy tắc kết hợp</Label>
            <Textarea id="g-conj" rows={2} value={form.conjugation} onChange={(e) => setForm({ ...form, conjugation: e.target.value })} placeholder="Ví dụ: Danh từ + 에, sau đó thêm 있어요/없어요" />
          </div>
          <div>
            <Label>Ví dụ</Label>
            {form.examples.map((ex, i) => (
              <div key={i} className="mb-2 grid gap-2 sm:grid-cols-2">
                <Input
                  className="lang-ko"
                  value={ex.ko}
                  onChange={(e) => setForm({ ...form, examples: form.examples.map((y, m) => (m === i ? { ...y, ko: e.target.value } : y)) })}
                  placeholder="Câu tiếng Hàn"
                  aria-label={`Ví dụ tiếng Hàn ${i + 1}`}
                />
                <Input
                  value={ex.vi}
                  onChange={(e) => setForm({ ...form, examples: form.examples.map((y, m) => (m === i ? { ...y, vi: e.target.value } : y)) })}
                  placeholder="Dịch tiếng Việt"
                  aria-label={`Dịch ví dụ ${i + 1}`}
                />
              </div>
            ))}
            <Button size="sm" variant="ghost" onClick={() => setForm({ ...form, examples: [...form.examples, { ko: "", vi: "" }] })}>
              + Thêm ví dụ
            </Button>
          </div>
          <div>
            <Label htmlFor="g-compare">So sánh cấu trúc dễ nhầm</Label>
            <Textarea id="g-compare" rows={2} value={form.comparison} onChange={(e) => setForm({ ...form, comparison: e.target.value })} />
          </div>
          <div>
            <Label htmlFor="g-mistake">Lỗi thường mắc</Label>
            <Textarea id="g-mistake" rows={2} value={form.common_mistake} onChange={(e) => setForm({ ...form, common_mistake: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={() => setShowForm(false)}>Hủy</Button>
            <Button onClick={save} disabled={saving}>{saving ? "Đang lưu..." : "Lưu ngữ pháp"}</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
