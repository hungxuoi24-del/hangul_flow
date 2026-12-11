/** Chụp phần Hoạt động gần đây + luồng quiz end-to-end. */
import { chromium } from "playwright";

const BASE = "http://localhost:5173";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

// 1. Hoạt động gần đây
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.getByText("Hoạt động gần đây").scrollIntoViewIfNeeded();
await page.waitForTimeout(300);
await page.screenshot({ path: "screenshots/11-hoat-dong.png" });

// 2. Vào Phòng luyện tập → tab Trắc nghiệm → làm quiz câu đầu
await page.goto(BASE + "/practice", { waitUntil: "networkidle" });
await page.getByRole("tab", { name: "Trắc nghiệm" }).click();
await page.waitForTimeout(400);
await page.screenshot({ path: "screenshots/12-quiz-picker.png" });

// Chọn bài học đầu tiên nếu có
const lessonBtn = page.locator("ul button").first();
if (await lessonBtn.count()) {
  await lessonBtn.click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: "screenshots/13-quiz-cau-hoi.png" });
  // Chọn đáp án đầu rồi kiểm tra
  const opt = page.locator('[role="radio"]').first();
  if (await opt.count()) {
    await opt.click();
    await page.getByRole("button", { name: "Kiểm tra đáp án" }).click();
    await page.waitForTimeout(400);
    await page.screenshot({ path: "screenshots/14-quiz-phan-hoi.png" });
  }
}

// 3. Mobile: luyện viết
const mob = await browser.newPage({ viewport: { width: 390, height: 844 } });
await mob.goto(BASE + "/practice", { waitUntil: "networkidle" });
await mob.getByRole("tab", { name: "Luyện viết" }).click();
await mob.getByRole("button", { name: "Bắt đầu luyện viết" }).click();
await mob.waitForTimeout(500);
await mob.screenshot({ path: "screenshots/15-mobile-luyen-viet.png" });

await browser.close();
console.log(errors.length ? "ERRORS: " + errors.join(" | ") : "OK khong loi");
