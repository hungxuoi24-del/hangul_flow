/** Ghép tách âm tiết Hangul — chuẩn mã Unicode syllable blocks.
 *
 * Âm tiết = (initial * 588) + (medial * 28) + final + 0xAC00.
 * Hỗ trợ gõ từng jamo, xóa lùi đúng cách (tách final → medial → syllable).
 */

const BASE = 0xac00;
const INITIAL_COUNT = 19;
const MEDIAL_COUNT = 21;
const FINAL_COUNT = 28;
const MEDIAL_PER_INITIAL = MEDIAL_COUNT * FINAL_COUNT; // 588

const INITIALS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
const MEDIALS = ["ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅘ", "ㅙ", "ㅚ", "ㅛ", "ㅜ", "ㅝ", "ㅞ", "ㅟ", "ㅠ", "ㅡ", "ㅢ", "ㅣ"];
const FINALS = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];

// Compat jamo → index trong bảng
const INITIAL_MAP = new Map<string, number>();
[...INITIALS].forEach((ch, i) => INITIAL_MAP.set(ch, i));
const MEDIAL_MAP = new Map<string, number>();
MEDIALS.forEach((ch, i) => MEDIAL_MAP.set(ch, i));
const FINAL_MAP = new Map<string, number>();
FINALS.forEach((ch, i) => { if (ch) FINAL_MAP.set(ch, i); });

// Ghép 2 jamo đơn → nguyên âm phức / batchim kép (chuỗi 2 ký tự đơn → 1 ký tự combo)
const MEDIAL_COMBOS = new Map<string, string>([
  ["ㅗㅏ", "ㅘ"], ["ㅗㅐ", "ㅙ"], ["ㅗㅣ", "ㅚ"],
  ["ㅜㅓ", "ㅝ"], ["ㅜㅔ", "ㅞ"], ["ㅜㅣ", "ㅟ"],
  ["ㅡㅣ", "ㅢ"],
]);
const FINAL_COMBOS = new Map<string, string>([
  ["ㄱㅅ", "ㄳ"], ["ㄴㅈ", "ㄵ"], ["ㄴㅎ", "ㄶ"],
  ["ㄹㄱ", "ㄺ"], ["ㄹㅁ", "ㄻ"], ["ㄹㅂ", "ㄼ"],
  ["ㄹㅅ", "ㄽ"], ["ㄹㅌ", "ㄾ"], ["ㄹㅍ", "ㄿ"], ["ㄹㅎ", "ㅀ"],
  ["ㅂㅅ", "ㅄ"],
]);

// Phân giải ngược khi xóa lùi: nguyên âm phức → nguyên âm đơn đầu; batchim kép → batchim đơn đầu
const MEDIAL_DECOMPOSE = new Map<string, string>([
  ["ㅘ", "ㅗ"], ["ㅙ", "ㅗ"], ["ㅚ", "ㅗ"],
  ["ㅝ", "ㅜ"], ["ㅞ", "ㅜ"], ["ㅟ", "ㅜ"],
  ["ㅢ", "ㅡ"],
]);
// Batchim kép → [batchim giữ lại, jamo tách ra]
const FINAL_SPLIT = new Map<string, [string, string]>([
  ["ㄳ", ["ㄱ", "ㅅ"]], ["ㄵ", ["ㄴ", "ㅈ"]], ["ㄶ", ["ㄴ", "ㅎ"]],
  ["ㄺ", ["ㄹ", "ㄱ"]], ["ㄻ", ["ㄹ", "ㅁ"]], ["ㄼ", ["ㄹ", "ㅂ"]],
  ["ㄽ", ["ㄹ", "ㅅ"]], ["ㄾ", ["ㄹ", "ㅌ"]], ["ㄿ", ["ㄹ", "ㅍ"]], ["ㅀ", ["ㄹ", "ㅎ"]],
  ["ㅄ", ["ㅂ", "ㅅ"]],
]);

/** Ghép một jamo vào cụm đang gõ, trả về chuỗi mới. */
export function appendJamo(current: string, jamo: string): string {
  const isInitial = INITIAL_MAP.has(jamo);
  const isMedial = MEDIAL_MAP.has(jamo);
  const isFinal = FINAL_MAP.has(jamo);
  if (!isInitial && !isMedial && !isFinal) return current + jamo;

  const last = [...current].pop() ?? "";
  const code = last.codePointAt(0) ?? 0;

  // Âm tiết hoàn chỉnh hiện tại?
  if (code >= BASE && code <= BASE + INITIAL_COUNT * MEDIAL_PER_INITIAL - 1) {
    const s = code - BASE;
    const initial = Math.floor(s / MEDIAL_PER_INITIAL);
    const medial = Math.floor((s % MEDIAL_PER_INITIAL) / FINAL_COUNT);
    const finalIdx = s % FINAL_COUNT;

    if (isMedial) {
      // Ghép nguyên âm phức (ㅗ+ㅏ=ㅘ, ㅜ+ㅓ=ㅝ, ...)
      const comboStr = MEDIAL_COMBOS.get(MEDIALS[medial] + jamo);
      const comboIdx = comboStr ? MEDIAL_MAP.get(comboStr) : undefined;
      if (comboIdx !== undefined && finalIdx === 0) {
        return current.slice(0, -1) + String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + comboIdx * FINAL_COUNT);
      }
      if (finalIdx === 0) {
        return current + jamo; // nguyên âm mới → âm tiết mới (바+ㅏ → 바아)
      }
      // Có batchim mà gõ nguyên âm → tách batchim thành initial của âm tiết mới,
      // âm tiết 1 mất batchim (마+ㅂ+ㅏ → 마+바, 목+ㅏ → 모+바, 값+ㅣ → 갑+시)
      const batchim = FINALS[finalIdx];
      // Batchim kép → giữ phần đầu làm batchim, phần sau thành initial của âm tiết mới (값+ㅣ → 갑 + 시)
      const split = FINAL_SPLIT.get(batchim);
      const keepBatchim = split ? split[0] : "";
      const nextInitial = INITIAL_MAP.get(split ? split[1] : batchim);
      const nextMedial = MEDIAL_MAP.get(jamo);
      if (nextInitial !== undefined && nextMedial !== undefined) {
        const keepIdx = keepBatchim ? FINAL_MAP.get(keepBatchim)! : 0;
        return (
          current.slice(0, -1) +
          String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + medial * FINAL_COUNT + keepIdx) +
          String.fromCodePoint(BASE + nextInitial * MEDIAL_PER_INITIAL + nextMedial * FINAL_COUNT)
        );
      }
      return current + jamo;
    }
    if (isFinal && finalIdx === 0) {
      return current.slice(0, -1) + String.fromCodePoint(code + FINAL_MAP.get(jamo)!);
    }
    // Batchim kép (ㄱ+ㅅ=ㄳ, ㄹ+ㄱ=ㄺ...)
    if (isFinal && finalIdx > 0) {
      const comboStr = FINAL_COMBOS.get(FINALS[finalIdx] + jamo);
      const comboIdx = comboStr ? FINAL_MAP.get(comboStr) : undefined;
      if (comboIdx !== undefined) {
        return current.slice(0, -1) + String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + medial * FINAL_COUNT + comboIdx);
      }
    }
    return current + jamo; // tách sang âm tiết mới
  }

  // Jongseong standalone (ㄱ, ㄴ...) + nguyên âm → thành âm tiết
  const initialIdx = INITIAL_MAP.get(last);
  if (initialIdx !== undefined && isMedial) {
    const medialIdx = MEDIAL_MAP.get(jamo)!;
    return current.slice(0, -1) + String.fromCodePoint(BASE + initialIdx * MEDIAL_PER_INITIAL + medialIdx * FINAL_COUNT);
  }
  // Medial standalone (ㅏ...) + batchim → thêm final vào syllable
  const medialIdx = MEDIAL_MAP.get(last);
  if (medialIdx !== undefined && isFinal) {
    // Cần biết initial: tìm syllable chứa medial này ở vị trí cuối chuỗi
    // Trường hợp "가" đã ghép: code trong range; standalone medial hiếm → bỏ qua
    return current + jamo;
  }
  return current + jamo;
}


/** Xóa lùi thông minh: hoàn trả âm tiết về trạng thái trước khi gõ jamo cuối. */
export function backspaceHangul(current: string): string {
  if (!current) return current;
  const last = [...current].pop()!;
  const code = last.codePointAt(0) ?? 0;

  if (code >= BASE && code <= BASE + INITIAL_COUNT * MEDIAL_PER_INITIAL - 1) {
    const s = code - BASE;
    const initial = Math.floor(s / MEDIAL_PER_INITIAL);
    const medial = Math.floor((s % MEDIAL_PER_INITIAL) / FINAL_COUNT);
    const finalIdx = s % FINAL_COUNT;

    if (finalIdx > 0) {
      // Batchim kép → giữ lại batchim đơn đầu (몫 → 목)
      const decomp = FINAL_SPLIT.get(FINALS[finalIdx]);
      if (decomp !== undefined) {
        const first = FINAL_MAP.get(decomp[0]);
        if (first !== undefined) {
          return current.slice(0, -1) + String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + medial * FINAL_COUNT + first);
        }
      }
      return current.slice(0, -1) + String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + medial * FINAL_COUNT);
    }
    // Nguyên âm phức → tách về nguyên âm đơn trước đó (와 → 오)
    const decomp = MEDIAL_DECOMPOSE.get(MEDIALS[medial]);
    if (decomp !== undefined) {
      const singleIdx = MEDIAL_MAP.get(decomp);
      if (singleIdx !== undefined) {
        return current.slice(0, -1) + String.fromCodePoint(BASE + initial * MEDIAL_PER_INITIAL + singleIdx * FINAL_COUNT);
      }
    }
    // Tách hoàn toàn → chỉ còn consonant đầu
    return current.slice(0, -1) + INITIALS[initial];
  }
  return current.slice(0, -1);
}

/** Kiểm tra chuỗi là tiếng Hàn. */
export function isHangul(text: string): boolean {
  return /[가-힯ㄱ-ㅎㅏ-ㅣ]/.test(text);
}
