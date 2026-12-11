#!/usr/bin/env node
// OGP 画像（og/<分子ID>.png, og/site.png）とアイコン（icons/*.png）を作る。
// ブラウザ（Playwright の Chromium）で HTML を描いて撮るので、Playwright が必要。
// 文字は端末のフォントで描く（Noto Sans JP があればそれを使う）。フォントが違うと絵も少し変わるので、
// CI では作り直さず、「全分子ぶんあるか・大きさが合っているか」だけを確かめる（tests/test_build.py）。
//
// 使い方: node scripts/make-images.mjs          足りない画像だけ作る
//         node scripts/make-images.mjs --all    全部作り直す
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const all = process.argv.includes("--all");
const mols = JSON.parse(readFileSync(join(ROOT, "data/molecules.json"), "utf8"));
const nQ = JSON.parse(readFileSync(join(ROOT, "data/questions.json"), "utf8")).questions.length;
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const fml = (f) => esc(f).replace(/(\d+)/g, "<sub>$1</sub>");
const FONT = `"Noto Sans JP","Hiragino Sans","Yu Gothic",sans-serif`;

const css = `*{box-sizing:border-box;margin:0}body{width:1200px;height:630px;font-family:${FONT};color:#14202b;
background:#f3f7fb;border-left:28px solid #0f8b8d;border-bottom:28px solid #ef6f3c;display:flex;flex-direction:column;padding:44px 56px 30px 44px}
.brand{font-size:40px;font-weight:900;letter-spacing:.04em}.brand span{color:#0f8b8d}
.row{flex:1;display:flex;align-items:center;gap:40px;min-height:0}
.l{flex:1;min-width:0}.k{font-size:30px;font-weight:700;color:#5d6b78}
.f{font-family:"Helvetica Neue",Arial,sans-serif;font-weight:900;color:#0f8b8d;line-height:1.1;white-space:nowrap}
.f sub{font-size:.5em}.n{font-size:60px;font-weight:900;line-height:1.25}
.tile{width:480px;height:340px;background:#fff;border-radius:32px;border:3px solid #d8e2ec;display:flex;align-items:center;justify-content:center;flex:none}
.tile svg{width:440px;height:auto}
.foot{font-size:30px;font-weight:700;color:#5d6b78}.foot b{color:#b4441a}`;

function molHtml(m) {
  const svg = readFileSync(join(ROOT, "img/mol", m.id + ".svg"), "utf8");
  // 化学式が長いほど小さくして、左の欄に収める
  const size = Math.max(54, Math.min(150, Math.floor(1050 / Math.max(4, m.formula.length))));
  const name = m.ja.length > 9 ? 44 : 60;
  return `<style>${css}</style><p class="brand">ぶんしん<span>だん</span></p>
<div class="row"><div class="l"><p class="k">分身は、この分子</p><p class="f" style="font-size:${size}px">${fml(m.formula)}</p><p class="n" style="font-size:${name}px">${esc(m.ja)}</p></div>
<div class="tile">${svg}</div></div>
<p class="foot">あなたの分身は、どの分子？ <b>${nQ}問の化学式診断</b></p>`;
}
const siteHtml = `<style>${css}.big{font-size:120px;font-weight:900;letter-spacing:.04em;line-height:1.15}.big span{color:#0f8b8d}
.lead{font-size:44px;font-weight:800;margin-top:14px}.tiles{display:flex;gap:18px;margin-top:30px}
.t{width:150px;height:150px;border:5px solid #14202b;border-radius:16px;background:#fff;font:900 50px "Helvetica Neue",Arial,sans-serif;display:flex;align-items:center;justify-content:center}
.t sub{font-size:.5em;align-self:flex-end;margin-bottom:40px}</style>
<div class="row"><div class="l"><p class="big">ぶんしん<span>だん</span></p><p class="lead">あなたの分身は、どの分子？</p>
<div class="tiles"><div class="t">H<sub>2</sub>O</div><div class="t">CO<sub>2</sub></div><div class="t">NaCl</div><div class="t">O<sub>3</sub></div><div class="t">NH<sub>3</sub></div></div></div></div>
<p class="foot">実在する分子だけから、1つを選びます。<b>${nQ}問・約2分の化学式診断</b></p>`;

const browser = await chromium.launch();
async function shot(html, file, w, h, transparent = false) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  await page.setContent(html);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: join(ROOT, file), omitBackground: transparent });
  await page.close();
}

mkdirSync(join(ROOT, "og"), { recursive: true });
let made = 0;
for (const m of mols) {
  const file = `og/${m.id}.png`;
  if (!all && existsSync(join(ROOT, file))) continue;
  await shot(molHtml(m), file, 1200, 630); made++;
}
if (all || !existsSync(join(ROOT, "og/site.png"))) { await shot(siteHtml, "og/site.png", 1200, 630); made++; }
// なくなった分子の画像は消す
const keep = new Set(mols.map((m) => m.id + ".png").concat("site.png"));
for (const f of readdirSync(join(ROOT, "og"))) if (!keep.has(f)) rmSync(join(ROOT, "og", f));

const icon = readFileSync(join(ROOT, "icons/icon.svg"), "utf8");
const iconPage = (px, pad) => `<style>*{margin:0}body{width:${px}px;height:${px}px;background:${pad ? "#0f8b8d" : "transparent"};display:flex;align-items:center;justify-content:center}svg{width:${px - 2 * pad}px;height:${px - 2 * pad}px}</style>${icon}`;
for (const [file, px, pad] of [["icons/icon-192.png", 192, 0], ["icons/icon-512.png", 512, 0], ["icons/icon-maskable-512.png", 512, 52]]) {
  if (!all && existsSync(join(ROOT, file))) continue;
  await shot(iconPage(px, pad), file, px, px, !pad); made++;
}
await browser.close();
console.log(`${made} 枚の画像を作りました`);
