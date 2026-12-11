/** Script kiểm tra UI: mở các trang chính, chụp ảnh màn hình, phát hiện lỗi. */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const BASE = "http://localhost:5173";
const OUT = "screenshots";
mkdirSync(OUT, { recursive: true });

const pages = [
  { path: "/", name: "01-tong-quan" },
  { path: "/lessons", name: "02-bai-hoc" },
  { path: "/lessons/new", name: "03-tao-bai-hoc" },
  { path: "/vocabulary", name: "04-tu-vung" },
  { path: "/grammar", name: "05-ngu-phap" },
  { path: "/practice", name: "06-phong-luyen-tap" },
  { path: "/review", name: "07-on-tap" },
  { path: "/progress", name: "08-tien-do" },
  { path: "/settings", name: "09-cai-dat" },
];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });

const consoleErrors = [];
page.on("console", (msg) => {
  if (msg.type() === "error") consoleErrors.push(`${msg.location().url}: ${msg.text()}`);
});
page.on("pageerror", (err) => consoleErrors.push(`PAGEERROR: ${err.message}`));

for (const p of pages) {
  await page.goto(BASE + p.path, { waitUntil: "networkidle" });
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${OUT}/${p.name}.png`, fullPage: false });
  console.log(`OK ${p.path} -> ${p.name}.png`);
}

// Chụp bản mobile
const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
await mobile.goto(BASE + "/", { waitUntil: "networkidle" });
await mobile.waitForTimeout(400);
await mobile.screenshot({ path: `${OUT}/10-mobile-tong-quan.png` });

await browser.close();

if (consoleErrors.length) {
  console.log("\nCONSOLE ERRORS:");
  for (const e of consoleErrors) console.log(" -", e);
  process.exit(1);
} else {
  console.log("\nKhong co loi console nao.");
}
