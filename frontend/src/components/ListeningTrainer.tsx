/** Luyện nghe — phát âm tiếng Hàn, nghe lại nhiều lần, chọn nghĩa đúng. */
import { useState } from "react";
import { api, type PracticeResult, type QuizQuestion } from "../lib/api";
import { Badge, Button, Card, ProgressBar } from "./ui";
import { speakKorean } from "../lib/utils";

interface Props {
  questions: QuizQuestion[];
  onFinish: (correct: number, total: number) => void | Promise<void>;
  onExit: () => void;
}

export default function ListeningTrainer({ questions, onFinish, onExit }: Props) {
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [playCount, setPlayCount] = useState(0);
  const [correctCount, setCorrectCount] = useState(0);
  const [finished, setFinished] = useState(false);

  const q = questions[index];

  if (!q) {
    return (
      <Card className="px-6 py-10 text-center">
        <p className="text-sm text-neutral-500">Không có câu nghe nào.</p>
        <Button className="mt-4" variant="secondary" onClick={onExit}>
          Quay lại
        </Button>
      </Card>
    );
  }

  const isCorrect = selected === q.answer;

  const check = () => {
    if (selected === null) return;
    setChecked(true);
    if (isCorrect) setCorrectCount((c) => c + 1);
    if (q.vocab_id) {
      void api
        .post<PracticeResult>("/practice/log", {
          vocabulary_id: q.vocab_id,
          log: { exercise_type: "listen", is_correct: isCorrect, answer_given: selected },
        })
        .catch(() => undefined);
    }
  };

  const next = async () => {
    if (index + 1 < questions.length) {
      setIndex(index + 1);
      setSelected(null);
      setChecked(false);
      setPlayCount(0);
    } else {
      setFinished(true);
      await onFinish(correctCount, questions.length);
    }
  };

  if (finished) {
    const pct = Math.round((correctCount / questions.length) * 100);
    return (
      <Card className="mx-auto max-w-lg px-6 py-10 text-center">
        <div className="text-5xl">🎧</div>
        <h2 className="mt-3 text-lg font-bold text-neutral-900">Hoàn thành luyện nghe!</h2>
        <p className="mt-1 text-sm text-neutral-600">
          Bạn nghe hiểu đúng <strong>{correctCount}</strong>/{questions.length} câu ({pct}%).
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
        <h1 className="text-base font-bold text-neutral-900">Luyện nghe và phản xạ</h1>
        <button onClick={onExit} className="text-sm text-neutral-400 hover:text-neutral-600">
          Thoát
        </button>
      </div>
      <ProgressBar value={index} max={questions.length} label={`Câu ${index + 1}/${questions.length}`} />

      <Card className="px-5 py-6">
        <p className="text-center text-sm text-neutral-600">{q.question}</p>

        <div className="mt-4 flex flex-col items-center">
          <button
            onClick={() => {
              setPlayCount((c) => c + 1);
              if (q.audio_text) speakKorean(q.audio_text);
            }}
            className="flex h-24 w-24 items-center justify-center rounded-full bg-primary-600 text-white shadow-lifted transition-transform hover:scale-105 hover:bg-primary-700"
            aria-label="Phát âm thanh"
          >
            <svg className="h-10 w-10" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
            </svg>
          </button>
          <span className="mt-2 text-xs text-neutral-400">Đã nghe {playCount} lần — nghe lại thoải mái nhé</span>
        </div>

        <ul className="mt-5 space-y-2" role="radiogroup" aria-label="Các đáp án">
          {q.options.map((opt) => {
            const isSelected = selected === opt;
            const isAnswer = opt === q.answer;
            let cls = "border-neutral-300 bg-white hover:border-primary-300 hover:bg-primary-50/40";
            if (checked) {
              if (isAnswer) cls = "border-emerald-500 bg-emerald-50 text-emerald-800";
              else if (isSelected) cls = "border-red-400 bg-red-50 text-red-700";
              else cls = "border-neutral-200 bg-white text-neutral-400";
            } else if (isSelected) {
              cls = "border-primary-500 bg-primary-50 text-primary-900";
            }
            return (
              <li key={opt}>
                <button
                  role="radio"
                  aria-checked={isSelected}
                  disabled={checked}
                  onClick={() => setSelected(opt)}
                  className={`w-full rounded-xl border px-4 py-3 text-left text-base transition-colors ${cls}`}
                >
                  {opt}
                </button>
              </li>
            );
          })}
        </ul>

        {checked && (
          <div className={`mt-4 rounded-xl px-4 py-3 text-sm ${isCorrect ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700"}`}>
            <div className="font-semibold">{isCorrect ? "✓ Chính xác!" : "✕ Chưa đúng."}</div>
            <div className="mt-1.5 text-neutral-700">
              Bạn vừa nghe: <strong className="lang-ko">{q.audio_text}</strong>
              {q.explanation_vi && <> — {q.explanation_vi}</>}
            </div>
          </div>
        )}

        <div className="mt-5 flex justify-end gap-2">
          {!checked ? (
            <Button size="lg" onClick={check} disabled={selected === null || playCount === 0}>
              Kiểm tra đáp án
            </Button>
          ) : (
            <Button size="lg" onClick={() => void next()}>
              {index + 1 < questions.length ? "Câu tiếp theo" : "Xem kết quả"}
            </Button>
          )}
        </div>

        <div className="mt-3 flex justify-center">
          <Badge>🎧 Nghe nhiều lần trước khi trả lời sẽ giúp nhớ âm của từ tốt hơn</Badge>
        </div>
      </Card>
    </div>
  );
}
