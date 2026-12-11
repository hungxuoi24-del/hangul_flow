/** Luyện viết vào vở — gợi ý → tự viết vào vở → mở đáp án → tự đánh giá mức nhớ.
 *
 * Ghi nhận luyện tập (exercise_type: write/recall) và cập nhật lịch ôn SRS.
 */
import { useState } from "react";
import { api, type PracticeResult, type VocabularyOut } from "../lib/api";
import { Badge, Button, Card, ProgressBar } from "./ui";
import { speakKorean } from "../lib/utils";

interface Props {
  vocabs: VocabularyOut[];
  mode: "handwriting" | "recall";
  onFinish: () => void | Promise<void>;
  onExit: () => void;
}

type Rating = "blackout" | "hard" | "good" | "easy";

const RATINGS: { key: Rating; label: string; quality: number; tone: string }[] = [
  { key: "blackout", label: "Không nhớ", quality: 0, tone: "bg-red-50 text-red-700 border-red-200 hover:bg-red-100" },
  { key: "hard", label: "Khó nhưng nhớ ra", quality: 3, tone: "bg-amber-50 text-amber-700 border-amber-200 hover:bg-amber-100" },
  { key: "good", label: "Nhớ bình thường", quality: 4, tone: "bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100" },
  { key: "easy", label: "Nhớ dễ dàng", quality: 5, tone: "bg-primary-50 text-primary-700 border-primary-200 hover:bg-primary-100" },
];

export default function HandwritingTrainer({ vocabs, mode, onFinish, onExit }: Props) {
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [rated, setRated] = useState<Rating | null>(null);
  const [nextDue, setNextDue] = useState<string | null>(null);
  const [finished, setFinished] = useState(false);

  const v = vocabs[index];

  if (!v) {
    return (
      <Card className="px-6 py-10 text-center">
        <p className="text-sm text-neutral-500">Không có từ nào để luyện.</p>
        <Button className="mt-4" variant="secondary" onClick={onExit}>
          Quay lại
        </Button>
      </Card>
    );
  }

  const exerciseType = mode === "recall" ? "recall" : "write";

  const submitRating = async (r: Rating) => {
    setRated(r);
    const quality = RATINGS.find((x) => x.key === r)?.quality ?? 4;
    try {
      const result = await api.post<PracticeResult>("/practice/log", {
        vocabulary_id: v.id,
        log: {
          exercise_type: exerciseType,
          is_correct: quality >= 3,
          rating: quality,
        },
      });
      setNextDue(result.next_due);
    } catch {
      // Lỗi ghi log không chặn việc học
    }
  };

  const next = async () => {
    if (index + 1 < vocabs.length) {
      setIndex(index + 1);
      setRevealed(false);
      setRated(null);
      setNextDue(null);
    } else {
      setFinished(true);
      await onFinish();
    }
  };

  if (finished) {
    return (
      <Card className="mx-auto max-w-lg px-6 py-10 text-center">
        <div className="text-5xl">✍️</div>
        <h2 className="mt-3 text-lg font-bold text-neutral-900">Hoàn thành luyện viết!</h2>
        <p className="mt-1 text-sm text-neutral-600">
          Bạn đã luyện {vocabs.length} từ. Các từ bạn đánh giá "khó" hoặc "không nhớ" sẽ quay lại trong buổi ôn gần nhất.
        </p>
        <Button className="mt-5" size="lg" onClick={onExit}>
          Hoàn thành
        </Button>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-base font-bold text-neutral-900">
          {mode === "recall" ? "Tự nhớ lại — không nhìn đáp án" : "Luyện viết vào vở"}
        </h1>
        <button onClick={onExit} className="text-sm text-neutral-400 hover:text-neutral-600">
          Thoát
        </button>
      </div>
      <ProgressBar value={index} max={vocabs.length} label={`Từ ${index + 1}/${vocabs.length}`} />

      <Card className="px-6 py-6 text-center">
        <div className="text-xs font-medium uppercase tracking-wide text-neutral-400">
          {mode === "recall" ? "Gợi ý — hãy tự gọi tên từ tiếng Hàn" : "Hãy viết từ tiếng Hàn này vào vở"}
        </div>

        <div className="mt-3 text-2xl font-bold text-neutral-900">{v.vietnamese}</div>
        {v.pos && <div className="mt-1 text-sm text-neutral-500">({v.pos})</div>}
        {v.example_vi && <div className="mt-3 rounded-lg bg-neutral-50 px-3 py-2 text-sm text-neutral-600">Trong câu: {v.example_vi}</div>}

        {!revealed ? (
          <div className="mt-6">
            <div className="rounded-xl border-2 border-dashed border-neutral-200 px-4 py-8 text-sm text-neutral-400">
              Viết đáp án vào vở của bạn. Khi xong, bấm nút bên dưới để đối chiếu.
            </div>
            <Button className="mt-4" size="lg" variant="secondary" onClick={() => setRevealed(true)}>
              Mở đáp án để so sánh
            </Button>
          </div>
        ) : (
          <div className="mt-6">
            <div className="rounded-xl bg-emerald-50 px-4 py-6">
              <div className="lang-ko text-4xl font-bold text-emerald-800">{v.korean}</div>
              {v.pronunciation && <div className="mt-1 text-sm text-emerald-700">Đọc: {v.pronunciation}</div>}
              {v.example_ko && (
                <div className="mt-3 border-t border-emerald-200/70 pt-3">
                  <div className="lang-ko text-base text-emerald-900">{v.example_ko}</div>
                  <div className="text-xs text-emerald-700">{v.example_vi}</div>
                </div>
              )}
              <button
                onClick={() => speakKorean(v.korean)}
                className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1.5 text-sm text-white hover:bg-emerald-700"
              >
                🔊 Nghe phát âm
              </button>
            </div>

            {v.common_mistake && <p className="mt-3 text-sm text-amber-700">⚠️ Lỗi thường gặp: {v.common_mistake}</p>}

            {!rated ? (
              <div className="mt-4">
                <p className="text-sm font-medium text-neutral-700">Bạn nhớ mức nào?</p>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {RATINGS.map((r) => (
                    <button
                      key={r.key}
                      onClick={() => void submitRating(r.key)}
                      className={`rounded-lg border px-3 py-2.5 text-sm font-medium transition-colors ${r.tone}`}
                    >
                      {r.label}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="mt-4">
                <Badge tone="success">Đã ghi nhận — ôn lại vào {nextDue ? new Date(nextDue).toLocaleDateString("vi-VN") : "sau"}</Badge>
                <Button className="mt-3 w-full" size="lg" onClick={() => void next()}>
                  {index + 1 < vocabs.length ? "Từ tiếp theo" : "Hoàn thành"}
                </Button>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
