// Test logic hangul.ts — chạy: node --experimental-strip-types scripts/test-hangul.ts
// Kỳ vọng theo hành vi IME tiếng Hàn chuẩn (2-set Dubeolsik logic).
import { appendJamo, backspaceHangul, isHangul } from "../src/lib/hangul.ts";

const type = (arr: string[]) => {
  let s = "";
  for (const j of arr) s = appendJamo(s, j);
  return s;
};

let pass = 0;
let fail = 0;
function assert(name: string, got: string, want: string) {
  if (got === want) {
    pass++;
  } else {
    fail++;
    console.log(`FAIL ${name}: got "${got}" want "${want}"`);
  }
}

// --- Ghép cơ bản ---
assert("갑", type(["ㄱ", "ㅏ", "ㅂ"]), "갑");
assert("갑시 (tách ㅄ)", type(["ㄱ", "ㅏ", "ㅂ", "ㅅ", "ㅣ"]), "갑시");
assert("한국", type(["ㅎ", "ㅏ", "ㄴ", "ㄱ", "ㅜ", "ㄱ"]), "한국");
assert("값", type(["ㄱ", "ㅏ", "ㅂ", "ㅅ"]), "값");
assert("운", type(["ㅇ", "ㅜ", "ㄴ"]), "운");
assert("갊 (ㄹ+ㅁ=ㄻ)", type(["ㄱ", "ㅏ", "ㄹ", "ㅁ"]), "갊");
assert("갋 (ㄹ+ㅂ=ㄼ)", type(["ㄱ", "ㅏ", "ㄹ", "ㅂ"]), "갋");
assert("웆 (ㄴ+ㅈ=ㄵ)", type(["ㅇ", "ㅜ", "ㄴ", "ㅈ"]), "욵"); // 욵 = ㅇ+ㅜ+ㄵ ✓ chuẩn IME
assert("읮 (ㅢ+ㅈ)", type(["ㅇ", "ㅡ", "ㅣ", "ㅈ"]), "읮");

// --- Nguyên âm phức ---
assert("와", type(["ㅇ", "ㅗ", "ㅏ"]), "와");
assert("워", type(["ㅇ", "ㅜ", "ㅓ"]), "워");
assert("의", type(["ㅇ", "ㅡ", "ㅣ"]), "의");
assert("의자", type(["ㅇ", "ㅡ", "ㅣ", "ㅈ", "ㅏ"]), "의자");

// --- Tách batchim sang âm tiết mới ---
// 마+ㅂ+ㅏ → 마+바 (IME thật: 마+ㅂ tạo 맙? Không — IME thật: 마 + ㅂ + ㅏ → 마+바)
assert("마바", type(["ㅁ", "ㅏ", "ㅂ", "ㅏ"]), "마바");
// 목+ㅏ → 모+가 (ㄱ tách thành initial của âm tiết mới)
assert("모+가 từ 목", appendJamo("목", "ㅏ"), "모가");
assert("가+바 từ 갑", appendJamo("갑", "ㅏ"), "가바");
// 값+ㅣ → 갑+시 (ㅄ giữ ㅂ làm batchim, ㅅ thành initial)
assert("갑+시 từ 값", appendJamo("값", "ㅣ"), "갑시");
// 몫+ㅏ → 목+사 (IME thật: ㅅ — phần cuối của ㄳ — tách làm initial, ㄱ giữ batchim)
assert("목+사 từ 몫", appendJamo("몫", "ㅏ"), "목사");

// --- Backspace chains ---
let b = "한국";
b = backspaceHangul(b);
assert("bs 한국", b, "한구");
b = backspaceHangul(b);
assert("bs 한구", b, "한ㄱ");
b = backspaceHangul(b);
assert("bs 한ㄱ", b, "한");
b = backspaceHangul(b);
assert("bs 한", b, "하");
b = backspaceHangul(b);
assert("bs 하", b, "ㅎ");

assert("bs 운", backspaceHangul("운"), "우");
assert("bs 몫", backspaceHangul("몫"), "목");
assert("bs 목", backspaceHangul("목"), "모");
assert("bs 와", backspaceHangul("와"), "오");
assert("bs 마바", backspaceHangul("마바"), "마ㅂ");
assert("bs 마ㅂ", backspaceHangul("마ㅂ"), "마");
assert("bs 갑시", backspaceHangul("갑시"), "갑ㅅ");
assert("bs 값", backspaceHangul("값"), "갑");
assert("bs 갑", backspaceHangul("갑"), "가");
assert("bs latin+hangul", backspaceHangul("abc한"), "abc하");
assert("bs empty", backspaceHangul(""), "");

// --- isHangul ---
assert("isHangul 한국", isHangul("한국") ? "t" : "f", "t");
assert("isHangul jamo", isHangul("ㄱㅏ") ? "t" : "f", "t");
assert("isHangul abc", isHangul("abc") ? "t" : "f", "f");

console.log(`${pass} passed, ${fail} failed`);
process.exit(fail > 0 ? 1 : 0);
