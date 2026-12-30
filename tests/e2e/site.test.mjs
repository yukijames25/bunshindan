// 画面のテスト（Playwright）。スマホ幅で実際に診断して、結果・共有・相性・図鑑・オフライン・読み上げ向けの作りを確かめる。
// 動かし方: npm run e2e   （Playwright と Chromium、axe-core が必要）
import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");
const AXE = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const load = (n) => JSON.parse(readFileSync(join(ROOT, "data", n + ".json"), "utf8"));
const M = load("molecules"), R = load("reactions"), Q = load("questions");
const N = Q.questions.length;
const B = require(join(ROOT, "logic.js"));
const TY = load("types").types;
/** answerAll に渡した keys（1〜5）から、タイプを求める。 */
const typeOf = (keys = "1524334251153442") => {
  const picks = Array.from({ length: N }, (_, i) => +keys[i % keys.length] - 1);
  return TY.find((t) => t.key === B.typeKey(Q.questions, picks, Q.axes.length));
};
const openMore = async (page) => { await page.click("#more > summary"); assert.equal(await page.$eval("#more", (d) => d.open), true); };
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json", ".xml": "application/xml", ".txt": "text/plain",
};

let server, base, browser;
test.before(async () => {
  server = createServer(async (req, res) => {
    const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const file = join(ROOT, path.endsWith("/") ? path + "index.html" : path);
    try {
      const body = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(body);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  base = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
test.after(async () => { await browser?.close(); server?.close(); });

async function phone(path = "", opts = {}) {
  const ctx = await browser.newContext({ ...devices["Pixel 5"], reducedMotion: "reduce", ...opts });
  const page = await ctx.newPage();
  const errors = [], requests = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("request", (r) => requests.push(r.url()));
  await page.goto(base + path);
  return { ctx, page, errors, requests };
}

/** 16問に答える。keys は 1〜5 の並び（足りなければくり返す）。 */
async function answerAll(page, keys = "1524334251153442") {
  await page.waitForSelector(".lv");
  for (let i = 0; i < N; i++) {
    await page.waitForFunction((n) => document.getElementById("qn").textContent.startsWith("Q" + n + " "), i + 1);
    await page.waitForTimeout(370); // 表示直後の入力は、ダブルタップよけで無視される
    await page.keyboard.press(keys[i % keys.length]);
  }
  await page.waitForSelector("#result:not([hidden])", { timeout: 8000 });
}

async function axe(page, where) {
  await page.addScriptTag({ content: AXE });
  const res = await page.evaluate(() => window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] }));
  const bad = res.violations.filter((v) => ["serious", "critical"].includes(v.impact))
    .map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`);
  assert.deepEqual(bad, [], where);
}

const overflow = (page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

test("16問に答えると、出典つきの結果・構造の絵・チャートが出る", async () => {
  const { ctx, page, errors } = await phone();
  await answerAll(page);
  const name = await page.textContent("#rname");
  const me = M.find((m) => m.ja === name);
  assert.ok(me, `結果「${name}」がデータにない`);
  assert.equal((await page.textContent("#rformula")).replace(/\s/g, ""), me.formula);
  assert.equal(await page.getAttribute("#rsrc", "href"), me.src);
  assert.equal(await page.textContent("#rfact"), me.fact);
  await openMore(page);
  assert.ok(await page.$eval("#rstruct", (img) => img.complete && img.naturalWidth > 0), "構造の絵が出ていない");
  assert.equal(await page.getAttribute("#rstruct", "alt"), `${me.ja}の構造の絵`);
  assert.equal(await page.$$eval("#wchart svg polygon.py", (e) => e.length), 1);
  assert.equal(await page.$$eval("#waxes .ax", (e) => e.length), Q.axes.length);
  const near = await page.textContent("#wnext");
  assert.ok(TY.some((t) => t.name !== typeOf().name && near === `${t.name}：${t.line}`), near);
  assert.ok((await page.textContent("#wsum")).includes(`「${typeOf().name}」`));
  assert.doesNotMatch(await page.textContent("main"), /undefined|NaN/);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("結果の主役はタイプ：名前・ひとこと・あるある3つ・取扱説明書・分身（呼び名・オチ・正式名と化学式）の順に出る", async () => {
  const { ctx, page, errors } = await phone();
  await answerAll(page);
  const ty = typeOf();
  assert.equal(await page.textContent("#rtype"), ty.name);
  assert.equal(await page.textContent("#rline"), ty.line);
  assert.deepEqual(await page.$$eval("#raru li", (e) => e.map((x) => x.textContent)), ty.aru);
  assert.equal(await page.textContent("#rgood"), ty.good);
  assert.equal(await page.textContent("#rbad"), ty.bad);
  const name = await page.textContent("#rname");
  const mol = M.find((m) => m.id === ty.mol);
  assert.equal(name, mol.ja, "タイプの分身と、出ている分子がちがう");
  assert.equal(await page.textContent("#rnick"), ty.nick);
  assert.equal(await page.textContent("#rochi"), ty.ochi);
  assert.equal((await page.textContent("#rformula")).replace(/\s/g, ""), mol.formula);
  const y = await page.evaluate(() => ["rtype", "rline", "raru", "rgood", "rnick", "rochi", "rname", "shareBox"].map((i) => document.getElementById(i).getBoundingClientRect().top));
  assert.deepEqual(y, [...y].sort((a, b) => a - b), "上から順に並んでいない");
  for (const id of ["rtype", "rline", "raru", "rgood", "rbad", "rnick", "rochi", "rname", "rformula"]) assert.equal(await page.isVisible("#" + id), true, id);
  assert.match(await page.textContent("#live"), new RegExp(`あなたのタイプは、${ty.name}。分身は、${ty.nick}です。`));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("「くわしく見る」は最初は閉じていて、開くと構造の絵・出典・なぜこのタイプ？・反応の一覧が見える。外には軸名が出ない", async () => {
  const { ctx, page, errors } = await phone();
  await answerAll(page);
  assert.equal(await page.$eval("#more", (d) => d.open), false);
  for (const id of ["rstruct", "rsrc", "rfact", "wchart", "plist", "rtags"]) assert.equal(await page.isVisible("#" + id), false, `閉じているのに ${id} が見えている`);
  // 閉じているあいだ、結果と共有の部分に軸の名前や「まんなか」は出ない
  const outside = (await page.textContent("#result")) + (await page.textContent("#shareBox"));
  for (const ax of Q.axes) { assert.ok(!outside.includes(ax.pos), ax.pos); assert.ok(!outside.includes(ax.neg), ax.neg); }
  assert.ok(!outside.includes("まんなか"));
  assert.equal(await page.$eval("#more > summary", (s) => s.textContent.trim()), "くわしく見る");
  // 順番：結果カード → 共有 → くわしく見る
  const y = await page.evaluate(() => ["result", "shareBox", "more"].map((i) => document.getElementById(i).getBoundingClientRect().top));
  assert.deepEqual(y, [...y].sort((a, b) => a - b));
  // キーボード（Enter）で開閉できる
  await page.focus("#more > summary");
  await page.keyboard.press("Enter");
  assert.equal(await page.$eval("#more", (d) => d.open), true);
  for (const id of ["rstruct", "rsrc", "rpage", "wchart", "wsum", "wnext", "plist", "rtags"]) assert.equal(await page.isVisible("#" + id), true, `開いたのに ${id} が見えない`);
  assert.equal(await page.$$eval("#rtags li", (e) => e.length), Q.axes.length);
  await page.keyboard.press("Enter");
  assert.equal(await page.$eval("#more", (d) => d.open), false);
  // もう一度診断すると、閉じた状態に戻る
  await page.keyboard.press("Enter");
  await page.click("#retry");
  await answerAll(page, "5151515151515151");
  assert.equal(await page.$eval("#more", (d) => d.open), false);
  assert.equal(await page.textContent("#rtype"), typeOf("5151515151515151").name);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("同じ答え方なら、何度やっても同じ結果になる", async () => {
  const names = [];
  for (let i = 0; i < 2; i++) {
    const { ctx, page } = await phone();
    await answerAll(page, "2244115533221144");
    names.push(await page.textContent("#rname"));
    await ctx.close();
  }
  assert.equal(names[0], names[1]);
});

test("共有リンクに入るのは分子の ID だけ。回答はどこにも送らない", async () => {
  const { ctx, page, requests } = await phone();
  await answerAll(page);
  const name = await page.textContent("#rname");
  const id = M.find((m) => m.ja === name).id;
  const url = await page.$eval("#copy", (b) => b.dataset.url);
  assert.equal(url, `${base}m/${id}/?from=share`);
  const x = new URL(await page.getAttribute("#share", "href"));
  assert.equal(x.origin + x.pathname, "https://x.com/intent/post");
  assert.equal(x.searchParams.get("url"), url);
  assert.match(x.searchParams.get("text"), /#ぶんしんだん/);
  const ty = typeOf();
  assert.ok(x.searchParams.get("text").includes(`わたしは「${ty.name}」。${ty.line}`), "共有文にタイプ名とひとことがない");
  assert.ok(x.searchParams.get("text").includes(`分身は「${ty.nick}」でした。`));
  assert.ok(!x.searchParams.get("text").includes(ty.aru[0]), "回答の中身が共有文に入っている");
  assert.equal(new URL(url).search, "?from=share");
  // 診断のあいだに出た通信は、ぜんぶ自分のサイトのファイルの読みこみ（GET）だけ
  const outside = requests.filter((u) => !u.startsWith(base) && !u.startsWith("data:"));
  assert.deepEqual(outside, [], "サイトの外への通信があります");
  assert.ok(requests.every((u) => !/[?&](picks|answers|q\d)=/.test(u)));
  await ctx.close();
});

test("演出：ふつうは「分身をさがしています」が出てから結果。飛ばすこともできる", async () => {
  const { ctx, page } = await phone("", { reducedMotion: "no-preference" });
  await page.waitForSelector(".lv");
  for (let i = 0; i < N; i++) { await page.waitForTimeout(370); await page.keyboard.press("3"); }
  await page.waitForSelector("#reveal:not([hidden])", { timeout: 2000 });
  assert.equal(await page.isHidden("#result"), true);
  await page.click("#skip");
  await page.waitForSelector("#result:not([hidden])", { timeout: 1000 });
  assert.equal(await page.isHidden("#reveal"), true);
  await ctx.close();
});

test("動きを減らす設定では、演出なしですぐ結果が出る", async () => {
  const { ctx, page } = await phone();
  await page.waitForSelector(".lv");
  for (let i = 0; i < N; i++) { await page.waitForTimeout(370); await page.keyboard.press("3"); }
  await page.waitForSelector("#result:not([hidden])", { timeout: 1000 });
  assert.equal(await page.isHidden("#reveal"), true);
  await ctx.close();
});

test("キーボードだけで答えられる（Tab と Enter）。答えるとフォーカスは次の質問へ", async () => {
  const { ctx, page } = await phone();
  await page.waitForSelector(".lv");
  await page.focus(".lv0");
  for (let i = 0; i < N; i++) {
    await page.waitForTimeout(370);
    if (i > 0) { // 質問文にフォーカスが移っているので、Tab で最初の答えへ
      assert.equal(await page.evaluate(() => document.activeElement.id), "qt");
      await page.keyboard.press("Tab");
    }
    assert.ok(await page.evaluate(() => document.activeElement.classList.contains("lv0")));
    const label = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
    assert.match(label, /^「.+」にとても近い/);
    await page.keyboard.press("Enter");
  }
  await page.waitForSelector("#result:not([hidden])");
  assert.equal(await page.evaluate(() => document.activeElement.id), "result");
  assert.match(await page.textContent("#live"), /結果が出ました。あなたのタイプは、.+。分身は、.+です。/);
  await ctx.close();
});

test("「ひとつ前に戻る」とブラウザの戻るで、前の質問に戻れる。前に選んだ答えに印がつく", async () => {
  const { ctx, page } = await phone();
  await page.waitForSelector(".lv");
  await page.waitForTimeout(370); await page.keyboard.press("1");
  await page.waitForTimeout(370); await page.keyboard.press("5");
  assert.match(await page.textContent("#qn"), /^Q3 /);
  await page.click("#back");
  await page.waitForFunction(() => document.getElementById("qn").textContent.startsWith("Q2 "));
  assert.equal(await page.$$eval(".lv.was", (e) => e.map((b) => b.dataset.k).join()), "4");
  await page.goBack();
  await page.waitForFunction(() => document.getElementById("qn").textContent.startsWith("Q1 "));
  assert.equal(await page.isHidden("#back"), true);
  await ctx.close();
});

test("前回の結果を、この端末の中から出せる", async () => {
  const { ctx, page } = await phone();
  assert.equal(await page.isHidden("#last"), true);
  await answerAll(page);
  const name = await page.textContent("#rname");
  await page.reload();
  await page.waitForSelector("#last:not([hidden])");
  await page.click("#last");
  await page.waitForSelector("#result:not([hidden])");
  assert.equal(await page.textContent("#rname"), name);
  await ctx.close();
});

test("古い共有リンク ?a=<分子ID> が動き、診断すると2人の相性が出る", async () => {
  const { ctx, page, errors } = await phone("?a=o2");
  await page.waitForSelector("#invite:not([hidden])");
  assert.match(await page.textContent("#invite"), /友だちの分身は「酸素」でした/);
  await answerAll(page);
  await page.waitForSelector("#react:not([hidden])");
  assert.match(await page.textContent("#xhead"), /友だち（酸素）/);
  assert.equal(await page.$$eval("#xbody .mtile", (e) => e.length), 2);
  assert.equal(await page.$eval("#react", (el) => el.closest("details") === null), true, "「混ぜると」が「くわしく見る」の中にある");
  assert.equal(await page.isVisible("#react"), true);
  const text = await page.textContent("#xbody");
  assert.ok(/反応します/.test(text) || /記録された反応はありません/.test(text));
  assert.match(text, /ふくまれる元素|同じ/);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("知らない分子 ID のリンクでも、ふつうに診断できる", async () => {
  const { ctx, page, errors } = await phone("?a=%3Cscript%3Ealert(1)%3C/script%3E");
  await page.waitForSelector(".lv");
  assert.equal(await page.isHidden("#invite"), true);
  await answerAll(page);
  assert.equal(await page.isHidden("#react"), true);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("友だちのリンクから診断すると、タイプの相性が必ず出る。化学の話は閉じた中にある", async () => {
  const T = JSON.parse(await readFile(join(ROOT, "data/types.json"), "utf8"));
  for (const friend of [TY[0], TY[15]]) {
    const { ctx, page, errors } = await phone(`?a=${friend.mol}`);
    await answerAll(page);
    await page.waitForSelector("#react:not([hidden])");
    const me = typeOf();
    const diff = [...me.key].map((c, i) => (c === friend.key[i] ? "=" : "x")).join("");
    const rel = T.relations.find((r) => r.diff === diff);
    assert.equal(await page.textContent("#xbody .rel"), rel.name);
    const text = await page.textContent("#xbody");
    for (const s of [me.name, friend.name, rel.aru, rel.tip]) assert.ok(text.includes(s), s);
    assert.equal(await page.isVisible("#xbody .chem .mix"), false);
    const post = new URL(await page.getAttribute("#xbody .acts a", "href")).searchParams;
    assert.ok(post.get("text").includes(rel.name));
    assert.equal(new URL(post.get("url")).search, `?a=${friend.mol}&b=${me.mol}`);
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test("レアは本物の反応がある組だけ。食塩と水はレアにしない", async () => {
  for (const [a, b, rare] of [["h2o", "acetylene", 1], ["menthol", "menthol", 1], ["nacl", "h2o", 0], ["he", "ar", 0]]) {
    const { ctx, page } = await phone(`?a=${a}&b=${b}`);
    await page.waitForSelector("#pairview:not([hidden])");
    assert.equal(await page.$$eval("#pvbody .rel", (e) => e.length), 1);
    assert.equal(await page.$$eval("#pvbody .rare", (e) => e.length), rare, `${a} ${b}`);
    if (rare) {
      await page.click("#pvbody .chem summary");
      assert.match(await page.textContent("#pvbody .chem"), /反応します/);
      await axe(page, "レアの相性");
    }
    assert.ok((await overflow(page)) <= 0);
    await ctx.close();
  }
});

test("?a=&b= で、2つの分子の相性だけを見られる（登録された反応と出典が出る）", async () => {
  const r = R.find((x) => x.pair[0] !== x.pair[1]);
  const { ctx, page, errors } = await phone(`?a=${r.pair[0]}&b=${r.pair[1]}`);
  await page.waitForSelector("#pairview:not([hidden])");
  assert.match(await page.textContent("#pvbody"), /反応します/);
  assert.ok((await page.$$eval("#pvbody .src a", (as) => as.map((a) => a.href))).includes(r.src));
  assert.match(await page.textContent("#pvbody .kind"), new RegExp(r.ja));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("スマホ幅（320・360・412px）とタブレット幅で、横にはみ出さない", async () => {
  const long = [...M].sort((a, b) => b.formula.length - a.formula.length)[0];
  for (const width of [320, 360, 412, 768]) {
    const { ctx, page } = await phone("?a=o2", { viewport: { width, height: 740 } });
    await page.waitForSelector(".lv");
    assert.ok(await overflow(page) <= 0, `${width}px 質問`);
    await answerAll(page);
    assert.ok(await overflow(page) <= 0, `${width}px 結果`);
    await openMore(page);
    assert.ok(await overflow(page) <= 0, `${width}px 結果（くわしく見る）`);
    for (const p of ["zukan/", `m/${long.id}/`, `?a=${long.id}&b=${long.id}`]) {
      await page.goto(base + p);
      await page.waitForLoadState("networkidle");
      assert.ok(await overflow(page) <= 0, `${width}px ${p}: ${await overflow(page)}px はみ出し`);
    }
    await ctx.close();
  }
});

test("押すところは、指で押せる大きさ（44px 以上）", async () => {
  const { ctx, page } = await phone("", { viewport: { width: 320, height: 640 } });
  await page.waitForSelector(".lv");
  const small = await page.$$eval(".lv", (bs) => bs.map((b) => b.getBoundingClientRect()).filter((r) => r.width < 44 || r.height < 44).length);
  assert.equal(small, 0);
  await answerAll(page);
  const box = await page.$eval("#more > summary", (s) => { const r = s.getBoundingClientRect(); return { w: r.width, h: r.height }; });
  assert.ok(box.w >= 44 && box.h >= 44, `「くわしく見る」が小さい: ${box.w}×${box.h}`);
  assert.ok(await overflow(page) <= 0);
  await ctx.close();
});

test("図鑑：名前・化学式・元素記号でさがせる", async () => {
  const { ctx, page, errors } = await phone("zukan/");
  assert.equal(await page.$$eval("#grid li:not([hidden])", (e) => e.length), M.length);
  await page.fill("#q", "カフェイン");
  assert.deepEqual(await page.$$eval("#grid li:not([hidden]) span", (e) => e.map((x) => x.textContent)), ["カフェイン"]);
  await page.fill("#q", "ｃｏ２"); // 全角でも
  assert.ok((await page.$$eval("#grid li:not([hidden]) span", (e) => e.map((x) => x.textContent))).includes("二酸化炭素"));
  await page.fill("#q", "Na");
  const withNa = M.filter((m) => /Na/.test(m.formula)).length;
  assert.equal(await page.$$eval("#grid li:not([hidden])", (e) => e.length), withNa);
  await page.fill("#q", "zzzz");
  assert.equal(await page.isVisible("#none"), true);
  assert.match(await page.textContent("#count"), /0種/);
  await page.fill("#q", "");
  await page.click("#grid li a >> nth=0");
  assert.match(page.url(), /\/m\/[a-z0-9]+\/$/);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("JS なしでも、分子ページと図鑑が読める（検索エンジン・SNS 向け）", async () => {
  const ctx = await browser.newContext({ javaScriptEnabled: false });
  const page = await ctx.newPage();
  const m = M.find((x) => R.some((r) => r.pair.includes(x.id)));
  await page.goto(`${base}m/${m.id}/`);
  // 分身になる分子は、見出しがタイプと呼び名になり、分子の名前は説明文に入る。ほかの分子は名前で始まる
  const ty = TY.find((t) => t.mol === m.id);
  assert.match(await page.title(), new RegExp(ty ? `^${ty.name}の分身は「${ty.nick}」` : `^${m.ja}`));
  assert.ok((await page.getAttribute('meta[name="description"]', "content")).includes(m.ja));
  assert.match(await page.textContent("h1"), new RegExp(m.ja));
  assert.equal(await page.textContent("article .fact"), m.fact);
  assert.ok((await page.$$eval(".rxs .rx", (e) => e.length)) >= 1);
  assert.equal(await page.getAttribute('meta[property="og:image"]', "content"), `https://yukijames25.github.io/bunshindan/og/${m.id}.png`);
  await page.click('nav[aria-label="現在地"] a >> nth=1');
  assert.equal(await page.$$eval("#grid li a", (e) => e.length), M.length);
  await ctx.close();
});

test("分子ページ：共有リンクから来たときだけ、さそい文が出る", async () => {
  const { ctx, page } = await phone("m/h2o/?from=share");
  assert.equal(await page.isVisible("#invite"), true);
  await page.goto(base + "m/h2o/");
  assert.equal(await page.isVisible("#invite"), false);
  assert.equal(await page.getAttribute(".acts a.p", "href"), "../../?a=h2o");
  await ctx.close();
});

test("オフラインでも、診断・図鑑・分子ページが動く（PWA）", async () => {
  const { ctx, page, errors } = await phone();
  await page.waitForSelector(".lv");
  // Service Worker がファイルを保存しおわり、このページを受け持つまで待つ
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, null, { timeout: 15000 });
  await ctx.setOffline(true);
  await page.reload();
  await answerAll(page);
  await openMore(page);
  assert.ok(await page.$eval("#rstruct", (img) => img.complete && img.naturalWidth > 0), "オフラインで構造の絵が出ない");
  assert.ok(await page.$eval("#rtype", (e) => e.textContent.length > 0), "オフラインでタイプが出ない");
  await page.goto(base + "zukan/");
  assert.equal(await page.$$eval("#grid li a", (e) => e.length), M.length);
  await page.goto(base + "m/caffeine/?from=share");
  assert.match(await page.textContent("h1"), /カフェイン/);
  await page.goto(base + "?a=o2");
  await page.waitForSelector("#invite:not([hidden])");
  assert.deepEqual(errors.filter((e) => !/ERR_INTERNET_DISCONNECTED/.test(e)), []);
  await ctx.close();
});

test("読み上げ・色のコントラスト（axe の重大な指摘がない）。明るい画面と暗い画面", async () => {
  for (const colorScheme of ["light", "dark"]) {
    const { ctx, page } = await phone("?a=o2", { colorScheme });
    await page.waitForSelector(".lv");
    await axe(page, `${colorScheme} 質問`);
    await answerAll(page);
    await axe(page, `${colorScheme} 結果`);
    await openMore(page);
    await axe(page, `${colorScheme} 結果（くわしく見る）`);
    for (const p of ["zukan/", "m/caffeine/", "m/he/", "?a=h2&b=o2"]) {
      await page.goto(base + p);
      await page.waitForLoadState("networkidle");
      await axe(page, `${colorScheme} ${p}`);
    }
    await ctx.close();
  }
});

test("manifest とアイコンが読める（ホーム画面に追加できる形）", async () => {
  const { ctx, page } = await phone();
  const href = await page.getAttribute('link[rel="manifest"]', "href");
  const res = await page.request.get(base + href);
  const man = await res.json();
  assert.equal(man.display, "standalone");
  for (const icon of man.icons) assert.equal((await page.request.get(base + icon.src)).status(), 200, icon.src);
  assert.ok(man.icons.some((i) => i.sizes === "512x512" && i.purpose === "maskable"));
  await ctx.close();
});

test("16タイプのどの名前も、幅320pxで1行に収まり、スタンプと重ならない", async () => {
  const { page, ctx } = await phone("", { viewport: { width: 320, height: 640 } });
  await page.waitForSelector(".lv");
  const names = load("types").types.map((t) => t.name);
  const bad = await page.evaluate(async (names) => {
    await document.fonts.ready;
    document.getElementById("result").hidden = false;
    const el = document.getElementById("rtype"), stamp = document.querySelector(".stamp");
    return names.filter((n) => {
      el.textContent = n;
      const range = document.createRange(); range.selectNodeContents(el);
      const r = range.getBoundingClientRect(), box = el.getBoundingClientRect(), s = stamp.getBoundingClientRect();
      const lines = new Set([...range.getClientRects()].map((x) => Math.round(x.top))).size;
      // スタンプは傾いた丸なので、外側の四角ではなく、中心と半径で比べる
      const cx = (s.left + s.right) / 2, cy = (s.top + s.bottom) / 2, rad = stamp.offsetWidth / 2;
      const dx = cx - Math.max(r.left, Math.min(cx, r.right)), dy = cy - Math.max(box.top, Math.min(cy, box.bottom));
      const overlaps = Math.hypot(dx, dy) < rad;
      return lines !== 1 || r.width > box.width || overlaps;
    });
  }, names);
  assert.deepEqual(bad, []);
  await ctx.close();
});

test("分身にならない分子でも、友だちのリンクと2人のリンクは今までどおり動く", async () => {
  const hidden = M.find((m) => m.id === "h2s");
  assert.ok(!TY.some((t) => t.mol === hidden.id));
  const a = await phone("?a=h2s");
  await a.page.waitForSelector(".lv");
  assert.match(await a.page.textContent("#invite"), new RegExp(hidden.ja));
  await a.ctx.close();
  const b = await phone("?a=h2s&b=o2");
  await b.page.waitForSelector("#pairview:not([hidden])");
  assert.match(await b.page.textContent("#pvhead"), new RegExp(hidden.ja));
  assert.deepEqual([...a.errors, ...b.errors], []);
  await b.ctx.close();
});

test("急いで続けてタップしても答えが抜けず、押した丸の色が次の質問に残らない", async () => {
  const { page, ctx } = await phone();
  await page.waitForSelector(".lv0");
  const color = () => page.$eval(".lv0 i", (e) => getComputedStyle(e).backgroundColor);
  const start = await color(), box = await page.locator(".lv0").boundingBox();
  const x = box.x + box.width / 2, y = box.y + 20;
  for (let i = 0; i < N; i++) {
    await page.touchscreen.tap(x, y);   // 同じ場所を押し続ける（質問が変わっても丸の位置は動かない）
    await page.waitForTimeout(230);
    if (i < N - 1) {
      assert.equal(await page.textContent("#qn"), `Q${i + 2} / ${N}`);
      assert.equal(await color(), start, `Q${i + 2}`);
    }
  }
  await page.waitForSelector("#result:not([hidden])");
  await ctx.close();
});
