/** Kiểm tra luồng đăng nhập trên giao diện thật. */
import { chromium } from "playwright";

const BASE = "http://localhost:5173";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

// 1. Chưa đăng nhập → bị chuyển đến trang đăng nhập
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.waitForTimeout(500);
await page.screenshot({ path: "screenshots/20-dang-nhap.png" });
console.log("URL sau khi mo /:", page.url());

// 2. Đăng nhập sai → thông báo tiếng Việt
await page.fill("#login-username", "quantri");
await page.fill("#login-password", "sai-mat-khau");
await page.getByRole("button", { name: "Đăng nhập" }).click();
await page.waitForTimeout(600);
await page.screenshot({ path: "screenshots/21-dang-nhap-sai.png" });

// 3. Đăng nhập đúng → vào Tổng quan
await page.fill("#login-password", "Admin-hf-2026!");
await page.getByRole("button", { name: "Đăng nhập" }).click();
await page.waitForTimeout(1000);
await page.screenshot({ path: "screenshots/22-tong-quan-sau-login.png" });
console.log("URL sau khi dang nhap:", page.url());

// 4. Cài đặt → phần quản trị tài khoản
await page.goto(BASE + "/settings", { waitUntil: "networkidle" });
await page.waitForTimeout(500);
await page.screenshot({ path: "screenshots/23-cai-dat-admin.png" });

await browser.close();
console.log(errors.length ? "ERRORS: " + errors.join(" | ") : "OK khong loi pageerror");
