/** Bàn phím Hangul ảo — ghép âm tiết đúng, dùng cho desktop và mobile.
 *
 * - Gõ jamo tuần tự, tự ghép thành âm tiết (ㄱ + ㅏ → 가; ㄱ+ㅏ+ㅂ → 갑).
 * - Nút xóa lùi tách âm tiết thông minh (갑 → 가 → ㄱ).
 * - Vẫn gõ được bằng bàn phím hệ thống; trên điện thoại có thể dùng bàn phím
 *   tiếng Hàn của hệ điều hành — component này là phương án dự phòng.
 */
import { useState } from "react";
import { appendJamo, backspaceHangul } from "../lib/hangul";

interface Props {
  value: string;
  onChange: (next: string) => void;
  onSubmit?: () => void;
  placeholder?: string;
  disabled?: boolean;
  ariaLabel?: string;
}

const CONSONANTS = ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ", "ㅂ", "ㅅ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ", "ㄲ", "ㄸ", "ㅃ", "ㅆ", "ㅉ"];
const VOWELS = ["ㅏ", "ㅑ", "ㅓ", "ㅕ", "ㅗ", "ㅛ", "ㅜ", "ㅠ", "ㅡ", "ㅣ", "ㅐ", "ㅔ", "ㅘ", "ㅝ", "ㅙ", "ㅞ", "ㅚ", "ㅟ", "ㅢ"];

export default function HangulKeyboard({ value, onChange, onSubmit, placeholder, disabled, ariaLabel }: Props) {
  const [showKeyboard, setShowKeyboard] = useState(false);

  const push = (jamo: string) => onChange(appendJamo(value, jamo));
  const backspace = () => onChange(backspaceHangul(value));
  const space = () => onChange(value + " ");

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <input
          type="text"
          className="lang-ko w-full rounded-xl border border-neutral-300 px-4 py-3 text-lg text-neutral-900 focus:border-primary-500 focus:outline-none"
          value={value}
          placeholder={placeholder ?? "Nhập tiếng Hàn…"}
          disabled={disabled}
          aria-label={ariaLabel ?? "Nhập tiếng Hàn"}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && onSubmit) {
              e.preventDefault();
              onSubmit();
            }
          }}
        />
        <button
          type="button"
          className={`shrink-0 rounded-xl border px-3 text-sm font-medium transition-colors ${
            showKeyboard ? "border-primary-500 bg-primary-50 text-primary-700" : "border-neutral-300 bg-white text-neutral-600"
          }`}
          onClick={() => setShowKeyboard((s) => !s)}
          aria-expanded={showKeyboard}
          aria-label="Bật/tắt bàn phím tiếng Hàn"
        >
          가/abc
        </button>
      </div>

      {showKeyboard && (
        <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3" role="group" aria-label="Bàn phím tiếng Hàn">
          {/* Hàng nguyên âm */}
          <div className="mb-2 flex flex-wrap gap-1.5">
            {VOWELS.map((v) => (
              <button
                key={v}
                type="button"
                disabled={disabled}
                onClick={() => push(v)}
                className="lang-ko h-10 w-10 min-h-11 min-w-11 rounded-lg border border-neutral-200 bg-white text-lg text-neutral-800 transition-colors hover:border-primary-400 hover:bg-primary-50 active:bg-primary-100 sm:h-10 sm:w-10"
              >
                {v}
              </button>
            ))}
          </div>
          {/* Hàng phụ âm */}
          <div className="mb-2 flex flex-wrap gap-1.5">
            {CONSONANTS.map((c) => (
              <button
                key={c}
                type="button"
                disabled={disabled}
                onClick={() => push(c)}
                className="lang-ko h-10 w-10 min-h-11 min-w-11 rounded-lg border border-neutral-200 bg-white text-lg text-neutral-800 transition-colors hover:border-primary-400 hover:bg-primary-50 active:bg-primary-100 sm:h-10 sm:w-10"
              >
                {c}
              </button>
            ))}
          </div>
          {/* Hàng điều khiển */}
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              disabled={disabled}
              onClick={space}
              className="h-10 flex-1 rounded-lg border border-neutral-200 bg-white text-sm text-neutral-700 hover:bg-neutral-100"
            >
              ␣ Khoảng trắng
            </button>
            <button
              type="button"
              disabled={disabled}
              onClick={backspace}
              className="h-10 rounded-lg border border-neutral-200 bg-white px-4 text-sm text-neutral-700 hover:bg-neutral-100"
            >
              ⌫ Xóa
            </button>
            {onSubmit && (
              <button
                type="button"
                disabled={disabled || !value.trim()}
                onClick={onSubmit}
                className="h-10 rounded-lg bg-primary-600 px-5 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50"
              >
                Trả lời
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
