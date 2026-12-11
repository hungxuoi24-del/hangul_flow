/** Tiện ích dùng chung. */

import type { ReactNode } from "react";

/** Phát âm tiếng Hàn bằng Web Speech API (nếu trình duyệt hỗ trợ). */
export function speakKorean(text: string, rate = 0.9): void {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "ko-KR";
  utter.rate = rate;
  window.speechSynthesis.speak(utter);
}

export function speechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/** Chọn giọng tiếng Hàn nếu có. */
export function koreanVoice(): SpeechSynthesisVoice | null {
  if (!speechSupported()) return null;
  return window.speechSynthesis.getVoices().find((v) => v.lang.startsWith("ko")) ?? null;
}

export function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}

const WEEKDAYS_VI = ["Chủ nhật", "Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy"];

export function formatDateVi(iso: string): string {
  const d = new Date(iso + (iso.length === 10 ? "T00:00:00" : ""));
  if (Number.isNaN(d.getTime())) return iso;
  return `${WEEKDAYS_VI[d.getDay()]}, ${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}`;
}

export function formatDateTimeVi(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.getDate()}/${d.getMonth() + 1} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

/** Nhãn loại nhiệm vụ bằng tiếng Việt. */
export const TASK_KIND_LABELS: Record<string, string> = {
  review_old: "Ôn tập kiến thức cũ",
  learn_vocab: "Học từ vựng mới",
  learn_grammar: "Hiểu ngữ pháp mới",
  handwriting: "Luyện viết",
  recall: "Tự nhớ lại",
  quiz: "Trắc nghiệm",
  listening: "Luyện nghe",
  final_test: "Kiểm tra cuối buổi",
};

export const EXERCISE_TYPE_LABELS: Record<string, string> = {
  recognize: "Nhận diện",
  recall: "Tự nhớ lại",
  write: "Viết",
  use: "Dùng trong câu",
  listen: "Nghe",
  grammar_choice: "Chọn ngữ pháp",
  grammar_fill: "Điền ngữ pháp",
};

/** Trạng thái ghi nhớ bằng tiếng Việt. */
export const REVIEW_STATE_LABELS: Record<string, string> = {
  new: "Chưa học",
  learning: "Đang học",
  reviewing: "Đang ôn",
  mastered: "Đã thành thạo",
};

export function Section({ title, subtitle, children, action }: { title: string; subtitle?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="rounded-xl border border-neutral-200 bg-white shadow-card">
      <div className="flex items-start justify-between gap-3 border-b border-neutral-100 px-5 py-4">
        <div>
          <h2 className="text-base font-semibold text-neutral-900">{title}</h2>
          {subtitle && <p className="mt-0.5 text-sm text-neutral-500">{subtitle}</p>}
        </div>
        {action}
      </div>
      <div className="px-5 py-4">{children}</div>
    </section>
  );
}
