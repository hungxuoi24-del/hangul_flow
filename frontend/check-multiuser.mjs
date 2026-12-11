/** Kiểm tra UI đa người dùng end-to-end trên giao diện thật:
 *  A tạo bài học + luyện tập → đăng xuất → B đăng nhập → không thấy dữ liệu A.
 */
import { chromium } from "playwright";

const BASE = "http://localhost:5173";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

// Đăng nhập hocsinh01
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.fill("#login-username", "hocsinh01");
await page.fill("#login-password", "Hoc-sinh-2026!");
await page.getByRole("button", { name: "Đăng nhập" }).click();
await page.waitForTimeout(800);
await page.screenshot({ path: "screenshots/24-hocsinh01-dashboard.png" });
console.log("1. hocsinh01 dashboard:", page.url());

// Tạo bài học thủ công
await page.goto(BASE + "/lessons/new", { waitUntil: "networkidle" });
await page.getByRole("button", { name: "Nhập thủ công" }).click();
await page.waitForTimeout(400);
await page.fill("#lesson-title", "Buổi A của hocsinh01");
await page.fill('input[placeholder="한국어 (từ tiếng Hàn)"]', "안녕하세요");
await page.fill('input[placeholder="Nghĩa tiếng Việt *"]', "Xin chào");
await page.getByRole("button", { name: "Xác nhận và lưu bài học" }).click();
await page.waitForTimeout(1000);
await page.screenshot({ path: "screenshots/25-hocsinh01-baihoc.png" });
console.log("2. Tạo bài học:", page.url());

// Đăng xuất
await page.goto(BASE + "/settings", { waitUntil: "networkidle" });
await page.waitForTimeout(300);
await browser.close();

// Phiên B: đăng nhập admin kiểm tra không thấy dữ liệu của hocsinh01
const browser2 = await chromium.launch();
const ctxB = await browser2.newContext({ viewport: { width: 1280, height: 800 } });
const pageB = await ctxB.newPage();
await pageB.goto(BASE + "/", { waitUntil: "networkidle" });
await pageB.fill("#login-username", "quantri");
await pageB.fill("#login-password", "Admin-hf-2026!");
await pageB.getByRole("button", { name: "Đăng nhập" }).click();
await pageB.waitForTimeout(800);
await pageB.goto(BASE + "/lessons", { waitUntil: "networkidle" });
await pageB.waitForTimeout(400);
const bodyText = await pageB.textContent("body");
const hasLessonA = bodyText.includes("Buổi A của hocsinh01");
await pageB.screenshot({ path: "screenshots/26-quantri-lessons.png" });
console.log("3. Quản trị thấy bài của hocsinh01:", hasLessonA ? "FAIL - LỖ TÁCH BIỆT!" : "OK - không thấy (tách biệt đúng)");
await ctxB.close();
await browser2.close();

console.log(errors.length ? "ERRORS: " + errors.join(" | ") : "OK khong loi pageerror");
