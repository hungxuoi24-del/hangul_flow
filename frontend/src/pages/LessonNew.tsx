/** Trang tạo bài học mới — tải ảnh OCR/AI hoặc nhập thủ công, có bước xem và xác nhận. */
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type GrammarExample, type GrammarOut, type LessonOut, type VocabularyOut } from "../lib/api";
import { Button, Card, ErrorBanner, Input, Label, Spinner, Textarea } from "../components/ui";
interface ExtractVocab {
  korean: string;
  vietnamese: string;
  pos?: string | null;
  pronunciation?: string | null;
  example_ko?: string | null;
  example_vi?: string | null;
  note?: string | null;
  from_ocr: boolean;
}

interface ExtractGrammar {
  structure: string;
  meaning: string;
  usage?: string | null;
  conjugation?: string | null;
  examples?: GrammarExample[];
  comparison?: string | null;
  common_mistake?: string | null;
  from_ocr: boolean;
}

interface ExtractResult {
  vocabularies: ExtractVocab[];
  grammar_points: ExtractGrammar[];
  uncertain: string[];
  ai_unavailable: boolean;
  message: string | null;
}

type Step = "upload" | "review" | "manual";

const MAX_FILE_MB = 5;
const ACCEPTED = ["image/png", "image/jpeg", "image/webp", "image/gif"];

export default function LessonNew() {
  const [step, setStep] = useState<Step>("upload");
  const [files, setFiles] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [extracting, setExtracting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Nội dung đang soạn (bản nháp — chưa lưu vào database)
  const [title, setTitle] = useState("");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [note, setNote] = useState("");
  const [vocabs, setVocabs] = useState<ExtractVocab[]>([]);
  const [grammars, setGrammars] = useState<ExtractGrammar[]>([]);
  const [uncertain, setUncertain] = useState<string[]>([]);
  const [aiNotice, setAiNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    // Dọn URL preview khi rời trang
    return () => previews.forEach((p) => URL.revokeObjectURL(p));
  }, [previews]);

  const addFiles = useCallback((list: FileList | null) => {
    if (!list) return;
    setError(null);
    const next: File[] = [];
    for (const f of Array.from(list)) {
      if (!ACCEPTED.includes(f.type)) {
        setError(`"${f.name}" không phải định dạng ảnh được hỗ trợ (PNG, JPEG, WebP, GIF).`);
        continue;
      }
      if (f.size > MAX_FILE_MB * 1024 * 1024) {
        setError(`"${f.name}" vượt quá ${MAX_FILE_MB} MB. Vui lòng chọn ảnh nhỏ hơn.`);
        continue;
      }
      next.push(f);
    }
    setFiles((prev) => [...prev, ...next].slice(0, 5));
    setPreviews((prev) => [...prev, ...next.map((f) => URL.createObjectURL(f))].slice(0, 5));
  }, []);

  const removeFile = (idx: number) => {
    URL.revokeObjectURL(previews[idx]);
    setFiles((prev) => prev.filter((_, i) => i !== idx));
    setPreviews((prev) => prev.filter((_, i) => i !== idx));
  };

  const moveFile = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= files.length) return;
    const nf = [...files];
    [nf[idx], nf[target]] = [nf[target], nf[idx]];
    const np = [...previews];
    [np[idx], np[target]] = [np[target], np[idx]];
    setFiles(nf);
    setPreviews(np);
  };

  const runExtract = async () => {
    if (files.length === 0) {
      setError("Vui lòng chọn ít nhất một ảnh.");
      return;
    }
    setExtracting(true);
    setError(null);
    try {
      const result = await api.upload<ExtractResult>("/ai/extract-lesson", files);
      if (result.ai_unavailable) {
        setAiNotice(result.message ?? "Chức năng nhận diện AI chưa được kích hoạt. Bạn có thể nhập thủ công bên dưới.");
        setStep("manual");
      } else if (result.vocabularies.length === 0 && result.grammar_points.length === 0) {
        setAiNotice(
          result.message ??
            "Không nhận diện được nội dung nào từ ảnh. Vui lòng thử ảnh rõ hơn hoặc nhập thủ công.",
        );
        setStep("manual");
      } else {
        setVocabs(result.vocabularies);
        setGrammars(result.grammar_points);
        setUncertain(result.uncertain);
        setStep("review");
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setExtracting(false);
    }
  };

  const switchManual = () => {
    setStep("manual");
    if (vocabs.length === 0 && grammars.length === 0) {
      setVocabs([{ korean: "", vietnamese: "", pos: "danh từ", from_ocr: false }]);
      setGrammars([]);
    }
  };

  const save = async () => {
    setError(null);
    if (!title.trim()) {
      setError("Vui lòng đặt tên bài học.");
      return;
    }
    const validVocabs = vocabs.filter((v) => v.korean.trim() && v.vietnamese.trim());
    const validGrammars = grammars.filter((g) => g.structure.trim() && g.meaning.trim());
    if (validVocabs.length === 0 && validGrammars.length === 0) {
      setError("Bài học cần có ít nhất một từ vựng hoặc một điểm ngữ pháp (đã điền đủ từ tiếng Hàn và nghĩa tiếng Việt).");
      return;
    }
    setSaving(true);
    try {
      const lesson = await api.post<LessonOut>("/lessons/confirm", {
        title: title.trim(),
        lesson_date: date,
        class_note: note,
        vocabularies: validVocabs.map((v) => ({ ...v, korean: v.korean.trim(), vietnamese: v.vietnamese.trim() })),
        grammar_points: validGrammars.map((g) => ({
          ...g,
          structure: g.structure.trim(),
          meaning: g.meaning.trim(),
          examples: (g.examples ?? []).filter((ex) => ex.ko.trim()),
        })),
      });
      navigate(`/lessons/${lesson.id}`, { state: { justCreated: true } });
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  };

  // -------------------------------------------------------------------------
  if (step === "review" || step === "manual") {
    return (
      <div className="space-y-4">
        <div>
          <h1 className="text-xl font-bold text-neutral-900">Kiểm tra nội dung bài học</h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Vui lòng rà soát và sửa từng mục trước khi lưu. Chỉ nội dung bạn xác nhận mới được dùng để học.
          </p>
        </div>

        {aiNotice && <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">{aiNotice}</div>}
        {error && <ErrorBanner message={error} />}
        {saving && <Spinner label="Đang lưu bài học..." />}

        <Card className="space-y-4 px-5 py-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="lesson-title">Tên bài học *</Label>
              <Input id="lesson-title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Ví dụ: Buổi 3: Mua sắm tại chợ" />
            </div>
            <div>
              <Label htmlFor="lesson-date">Ngày học</Label>
              <Input id="lesson-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
            </div>
          </div>
          <div>
            <Label htmlFor="lesson-note">Ghi chú nội dung trên lớp</Label>
            <Textarea id="lesson-note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ví dụ: Cô giao bài đọc trước đoạn hội thoại trang 45" />
          </div>
        </Card>

        {uncertain.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
            <div className="text-sm font-semibold text-amber-800">Phần cần kiểm tra thêm</div>
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-amber-700">
              {uncertain.map((u, i) => (
                <li key={i}>{u}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Từ vựng */}
        <Card className="px-5 py-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-neutral-900">Từ vựng ({vocabs.length})</h2>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setVocabs((p) => [...p, { korean: "", vietnamese: "", pos: "danh từ", from_ocr: false }])}
            >
              + Thêm từ
            </Button>
          </div>
          <div className="mt-3 space-y-3">
            {vocabs.map((v, i) => (
              <div key={i} className="grid gap-2 rounded-lg border border-neutral-100 bg-neutral-50/60 p-3 sm:grid-cols-[1fr_1fr_auto]">
                <div className="space-y-2">
                  <Input
                    className="lang-ko"
                    value={v.korean}
                    onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, korean: e.target.value } : x)))}
                    placeholder="한국어 (từ tiếng Hàn)"
                    aria-label={`Từ tiếng Hàn ${i + 1}`}
                  />
                  <Input
                    value={v.vietnamese}
                    onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, vietnamese: e.target.value } : x)))}
                    placeholder="Nghĩa tiếng Việt *"
                    aria-label={`Nghĩa tiếng Việt ${i + 1}`}
                  />
                </div>
                <div className="space-y-2">
                  <Input
                    value={v.pos ?? ""}
                    onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, pos: e.target.value } : x)))}
                    placeholder="Từ loại (danh từ, động từ...)"
                  />
                  <Input
                    value={v.pronunciation ?? ""}
                    onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, pronunciation: e.target.value } : x)))}
                    placeholder="Cách đọc"
                  />
                </div>
                <div className="flex items-start">
                  <Button variant="danger" size="sm" onClick={() => setVocabs((p) => p.filter((_, j) => j !== i))} aria-label="Xóa từ này">
                    Xóa
                  </Button>
                </div>
                {(v.from_ocr || v.korean) && (
                  <div className="sm:col-span-3 grid gap-2 sm:grid-cols-2">
                    <Input
                      className="lang-ko"
                      value={v.example_ko ?? ""}
                      onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, example_ko: e.target.value } : x)))}
                      placeholder="Câu ví dụ tiếng Hàn"
                    />
                    <Input
                      value={v.example_vi ?? ""}
                      onChange={(e) => setVocabs((p) => p.map((x, j) => (j === i ? { ...x, example_vi: e.target.value } : x)))}
                      placeholder="Dịch câu ví dụ"
                    />
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>

        {/* Ngữ pháp */}
        <Card className="px-5 py-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-neutral-900">Ngữ pháp ({grammars.length})</h2>
            <Button
              size="sm"
              variant="ghost"
              onClick={() =>
                setGrammars((p) => [...p, { structure: "", meaning: "", from_ocr: false, examples: [{ ko: "", vi: "" }] }])
              }
            >
              + Thêm cấu trúc
            </Button>
          </div>
          <div className="mt-3 space-y-3">
            {grammars.map((g, i) => (
              <div key={i} className="space-y-2 rounded-lg border border-neutral-100 bg-neutral-50/60 p-3">
                <div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]">
                  <Input
                    className="lang-ko"
                    value={g.structure}
                    onChange={(e) => setGrammars((p) => p.map((x, j) => (j === i ? { ...x, structure: e.target.value } : x)))}
                    placeholder="Cấu trúc (vd: N에 있어요/없어요)"
                    aria-label={`Cấu trúc ${i + 1}`}
                  />
                  <Input
                    value={g.meaning}
                    onChange={(e) => setGrammars((p) => p.map((x, j) => (j === i ? { ...x, meaning: e.target.value } : x)))}
                    placeholder="Ý nghĩa bằng tiếng Việt *"
                    aria-label={`Ý nghĩa ${i + 1}`}
                  />
                  <Button variant="danger" size="sm" onClick={() => setGrammars((p) => p.filter((_, j) => j !== i))} aria-label="Xóa cấu trúc này">
                    Xóa
                  </Button>
                </div>
                <Textarea
                  rows={2}
                  value={g.usage ?? ""}
                  onChange={(e) => setGrammars((p) => p.map((x, j) => (j === i ? { ...x, usage: e.target.value } : x)))}
                  placeholder="Cách sử dụng"
                />
                {(g.examples ?? []).map((ex, k) => (
                  <div key={k} className="grid gap-2 sm:grid-cols-2">
                    <Input
                      className="lang-ko"
                      value={ex.ko}
                      onChange={(e) =>
                        setGrammars((p) =>
                          p.map((x, j) =>
                            j === i
                              ? { ...x, examples: (x.examples ?? []).map((y, m) => (m === k ? { ...y, ko: e.target.value } : y)) }
                              : x,
                          ),
                        )
                      }
                      placeholder="Ví dụ tiếng Hàn"
                    />
                    <Input
                      value={ex.vi}
                      onChange={(e) =>
                        setGrammars((p) =>
                          p.map((x, j) =>
                            j === i
                              ? { ...x, examples: (x.examples ?? []).map((y, m) => (m === k ? { ...y, vi: e.target.value } : y)) }
                              : x,
                          ),
                        )
                      }
                      placeholder="Dịch ví dụ"
                    />
                  </div>
                ))}
              </div>
            ))}
          </div>
        </Card>

        <div className="flex flex-wrap gap-2 pb-4">
          <Button size="lg" onClick={save} disabled={saving}>
            Xác nhận và lưu bài học
          </Button>
          <Button size="lg" variant="secondary" onClick={() => setStep("upload")} disabled={saving}>
            Quay lại
          </Button>
        </div>
      </div>
    );
  }

  // -------------------------------------------------------------------------
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div>
        <h1 className="text-xl font-bold text-neutral-900">Tải bài học mới</h1>
        <p className="mt-0.5 text-sm text-neutral-500">
          Chụp ảnh trang sách tiếng Hàn của bạn, hệ thống sẽ nhận diện từ vựng và ngữ pháp để bạn kiểm tra.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <Card className="px-5 py-5">
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            addFiles(e.dataTransfer.files);
          }}
          className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-neutral-300 bg-neutral-50/70 px-6 py-10 text-center"
        >
          <svg className="h-10 w-10 text-neutral-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M18 6h.008v.008H18V6z" />
            <rect x="2.25" y="4.5" width="19.5" height="15" rx="2.25" />
          </svg>
          <p className="mt-3 text-sm text-neutral-600">Kéo thả ảnh vào đây hoặc</p>
          <label className="mt-3 cursor-pointer">
            <input type="file" accept={ACCEPTED.join(",")} multiple className="sr-only" onChange={(e) => addFiles(e.target.files)} />
            <span className="inline-flex items-center rounded-lg border border-neutral-300 bg-white px-4 py-2 text-sm font-medium text-neutral-700 hover:bg-neutral-50">
              Chọn ảnh từ thiết bị
            </span>
          </label>
          <p className="mt-3 text-xs text-neutral-400">PNG, JPEG, WebP hoặc GIF • tối đa {MAX_FILE_MB} MB mỗi ảnh • tối đa 5 ảnh</p>
        </div>

        {previews.length > 0 && (
          <ul className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3" aria-label="Ảnh đã chọn">
            {previews.map((p, i) => (
              <li key={p} className="group relative overflow-hidden rounded-lg border border-neutral-200">
                <img src={p} alt={`Ảnh bài học ${i + 1}`} className="aspect-[3/4] w-full object-cover" />
                <div className="absolute inset-x-0 top-0 flex justify-between bg-gradient-to-b from-black/60 to-transparent p-1.5">
                  <span className="rounded bg-black/50 px-1.5 py-0.5 text-[11px] text-white">{i + 1}</span>
                  <div className="flex gap-1">
                    <button
                      onClick={() => moveFile(i, -1)}
                      className="rounded bg-black/50 px-1.5 text-white disabled:opacity-40"
                      disabled={i === 0}
                      aria-label="Chuyển ảnh lên trước"
                    >
                      ←
                    </button>
                    <button
                      onClick={() => moveFile(i, 1)}
                      className="rounded bg-black/50 px-1.5 text-white disabled:opacity-40"
                      disabled={i === previews.length - 1}
                      aria-label="Chuyển ảnh xuống sau"
                    >
                      →
                    </button>
                    <button onClick={() => removeFile(i)} className="rounded bg-red-600/80 px-1.5 text-white" aria-label="Xóa ảnh">
                      ✕
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}

        <div className="mt-4 rounded-lg bg-primary-50/70 px-4 py-3 text-xs leading-relaxed text-primary-800">
          ℹ️ Ảnh bạn tải lên sẽ được gửi đến dịch vụ nhận diện AI bên ngoài (Anthropic) để trích xuất nội dung.
          Kết quả chỉ là bản nháp — bạn sẽ kiểm tra và xác nhận trước khi lưu.
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <Button size="lg" onClick={runExtract} disabled={extracting || files.length === 0}>
            {extracting ? "Đang xử lý ảnh..." : "Nhận diện nội dung từ ảnh"}
          </Button>
          <Button size="lg" variant="secondary" onClick={switchManual}>
            Nhập thủ công
          </Button>
        </div>
        {extracting && (
          <div className="mt-3">
            <Spinner label="Đang xử lý ảnh..." />
          </div>
        )}
      </Card>

      <p className="text-center text-sm text-neutral-400">
        Chưa dùng ảnh? <button className="font-medium text-primary-700 underline" onClick={switchManual}>Nhập bài học thủ công</button>
      </p>
    </div>
  );
}

// Xuất thêm kiểu dùng ở trang chi tiết
export type { VocabularyOut, GrammarOut };
