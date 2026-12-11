/** Bộ chạy quiz — hiển thị câu hỏi, chấm đáp án, giải thích bằng tiếng Việt, ghi kết quả.
 * Khi trả lời sai, có thể xin AI (Gemini) giải thích chi tiết hơn. */
import { useMemo, useState } from "react";
import { api, type ExplainResponse, type PracticeResult, type QuizQuestion } from "../lib/api";
import { Badge, Button, Card, ProgressBar } from "./ui";
import { speakKorean } from "../lib/utils";

interface Props {
  questions: QuizQuestion[];
  title: string;
  onFinish?: (correct: number, total: number) => void | Promise<void>;
  onExit: () => void;
}

function shuffleOptions(options: string[]): string[] {
  const arr = [...options];
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

export default function QuizRunner({ questions, title, onFinish, onExit }: Props) {
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [correctCount, setCorrectCount] = useState(0);
  const [logged, setLogged] = useState(false);
  const [finished, setFinished] = useState(false);
  const [aiExplanation, setAiExplanation] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  const q = questions[index];
  const options = useMemo(() => (q ? shuffleOptions(q.options) : [] as string[]), [q]);

  if (!q) {
    return (
      <Card className="px-6 py-10 text-center">
        <p className="text-sm text-neutral-500">Không có câu hỏi nào.</p>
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
    if (selected === q.answer) setCorrectCount((c) => c + 1);
  };

  // Ghi nhận kết quả vào backend (một lần mỗi câu)
  if (checked && !logged) {
    setLogged(true);
    const logBody: Record<string, unknown> = {
      log: {
        exercise_type: q.mode === "listen" ? "listen" : q.mode.startsWith("grammar") ? "grammar_choice" : "recognize",
        is_correct: isCorrect,
        answer_given: selected,
      },
    };
    if (q.vocab_id) logBody.vocabulary_id = q.vocab_id;
    if (q.grammar_id) logBody.grammar_point_id = q.grammar_id;
    void api
      .post<PracticeResult>("/practice/log", logBody)
      .catch(() => undefined); // lỗi ghi log không chặn việc học
  }

  const next = async () => {
    if (index + 1 < questions.length) {
      setIndex(index + 1);
      setSelected(null);
      setChecked(false);
      setLogged(false);
      setAiExplanation(null);
      setAiError(null);
    } else {
      setFinished(true);
      await onFinish?.(correctCount, questions.length);
    }
  };

  const askAi = async () => {
    if (!q || aiLoading) return;
    setAiLoading(true);
    setAiError(null);
    try {
      const data = await api.post<ExplainResponse>("/ai/explain", {
        question: q.question,
        correct_answer: q.answer,
        user_answer: selected ?? "",
        context_ko: q.prompt_ko ?? q.prompt ?? "",
        context_vi: q.prompt_vi ?? q.extra_example?.vi ?? "",
      });
      setAiExplanation(data.explanation);
    } catch (e) {
      setAiError((e as Error).message);
    } finally {
      setAiLoading(false);
    }
  };

  if (finished) {
    const pct = Math.round((correctCount / questions.length) * 100);
    return (
      <Card className="mx-auto max-w-lg px-6 py-10 text-center">
        <div className="text-5xl">{pct >= 70 ? "🎉" : pct >= 40 ? "💪" : "📖"}</div>
        <h2 className="mt-3 text-lg font-bold text-neutral-900">
          {pct >= 70 ? "Xuất sắc!" : pct >= 40 ? "Khá tốt, tiếp tục cố gắng!" : "Cần luyện thêm nhé!"}
        </h2>
        <p className="mt-1 text-sm text-neutral-600">
          Bạn trả lời đúng <strong>{correctCount}</strong>/{questions.length} câu ({pct}%).
        </p>
        <p className="mt-2 text-sm text-neutral-500">
          {pct >= 70
            ? "Hệ thống đã ghi nhận kết quả và sẽ tăng dần độ khó trong các lần ôn tới."
            : "Các câu trả lời sai sẽ được xếp lịch ôn lại sớm hơn trong trang Ôn tập."}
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
        <h1 className="text-base font-bold text-neutral-900">{title}</h1>
        <button onClick={onExit} className="text-sm text-neutral-400 hover:text-neutral-600">
          Thoát
        </button>
      </div>
      <ProgressBar value={index} max={questions.length} label={`Câu ${index + 1}/${questions.length}`} />

      <Card className="px-5 py-5">
        {/* Đề bài */}
        <div className="flex items-start justify-between gap-3">
          <p className="text-base font-medium text-neutral-900">{q.question}</p>
          {q.mode === "listen" && (
            <Badge tone="primary">🎧 Nghe</Badge>
          )}
        </div>

        {q.mode === "listen" && q.audio_text && (
          <button
            onClick={() => speakKorean(q.audio_text!)}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-primary-600 px-4 py-4 text-white transition-colors hover:bg-primary-700"
            aria-label="Phát âm thanh"
          >
            <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
            </svg>
            Phát âm thanh (nghe lại nhiều lần nếu cần)
          </button>
        )}

        {q.prompt_ko && <div className="lang-ko mt-2 text-2xl font-bold text-primary-800">{q.prompt_ko}</div>}
        {q.prompt_vi && <div className="mt-1 text-sm text-neutral-600">{q.prompt_vi}</div>}
        {q.prompt && <div className="lang-ko mt-2 rounded-lg bg-neutral-50 px-3 py-2 text-lg text-neutral-800">{q.prompt}</div>}

        {/* Đáp án */}
        <ul className="mt-4 space-y-2" role="radiogroup" aria-label="Các đáp án">
          {options.map((opt) => {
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
                  className={`flex w-full items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left text-base transition-colors ${cls}`}
                >
                  <span className={/^[가-힯㄰-㆏]/.test(opt) ? "lang-ko" : ""}>{opt}</span>
                  {checked && isAnswer && <span aria-hidden="true">✓</span>}
                  {checked && isSelected && !isAnswer && <span aria-hidden="true">✕</span>}
                </button>
              </li>
            );
          })}
        </ul>

        {/* Phản hồi */}
        {checked && (
          <div className={`mt-4 rounded-xl px-4 py-3 text-sm ${isCorrect ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700"}`}>
            <div className="font-semibold">{isCorrect ? "✓ Chính xác!" : "✕ Chưa đúng."}</div>
            <div className="mt-1">
              Đáp án đúng: <strong className={/^[가-힯]/.test(q.answer) ? "lang-ko" : ""}>{q.answer}</strong>
            </div>
            {q.explanation_vi && <div className="mt-1.5 text-neutral-700">{q.explanation_vi}</div>}
            {q.extra_example?.ko && (
              <div className="mt-2 border-t border-neutral-200/70 pt-2">
                <div className="lang-ko text-neutral-800">{q.extra_example.ko}</div>
                <div className="text-xs text-neutral-500">{q.extra_example.vi}</div>
              </div>
            )}
            {!isCorrect && (
              <div className="mt-3 border-t border-neutral-200/70 pt-3">
                {!aiExplanation ? (
                  <>
                    <Button size="sm" variant="secondary" onClick={() => void askAi()} disabled={aiLoading}>
                      {aiLoading ? "Đang xin giải thích..." : "🤖 Giải thích chi tiết bằng AI"}
                    </Button>
                    {aiError && <p className="mt-2 text-xs text-red-600">{aiError}</p>}
                  </>
                ) : (
                  <div className="rounded-lg bg-white/80 px-3 py-2.5 text-neutral-800">
                    <div className="text-xs font-semibold text-primary-700">Giải thích của AI</div>
                    <p className="mt-1 whitespace-pre-wrap">{aiExplanation}</p>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        <div className="mt-5 flex justify-end gap-2">
          {!checked ? (
            <Button size="lg" onClick={check} disabled={selected === null}>
              Kiểm tra đáp án
            </Button>
          ) : (
            <Button size="lg" onClick={() => void next()}>
              {index + 1 < questions.length ? "Câu tiếp theo" : "Xem kết quả"}
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
}
