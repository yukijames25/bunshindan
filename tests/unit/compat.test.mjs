// 2つの分子の相性（js/compat.js）のテスト。node --test tests/unit/*.test.mjs で動かす。
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const C = require("../../js/compat.js");
const load = (n) => JSON.parse(readFileSync(new URL(`../../data/${n}.json`, import.meta.url), "utf8"));
const M = load("molecules"), R = load("reactions");
const by = Object.fromEntries(M.map((m) => [m.id, m]));

test("化学式を原子の数に分ける（かっこ・2文字の元素）", () => {
  assert.deepEqual(C.parseFormula("Ca(HCO3)2"), { Ca: 1, H: 2, C: 2, O: 6 });
  assert.deepEqual(C.parseFormula("CH3COONa"), { C: 2, H: 3, O: 2, Na: 1 });
  assert.equal(C.atomCount("C6H12O6"), 24);
});

test("登録された反応は、順番を入れかえても見つかる", () => {
  const r = C.reactionFor(R, "o2", "h2");
  assert.equal(r.id, "h2_burn");
  assert.equal(C.reactionFor(R, "h2", "o2"), r);
  assert.equal(C.reactionFor(R, "he", "h2"), null);
});

test("全部の反応について、相性は「反応」になり、その反応が返る", () => {
  for (const r of R) {
    const c = C.compat(by[r.pair[0]], by[r.pair[1]], R);
    assert.equal(c.tier, "reaction", r.id);
    assert.equal(c.reaction.id, r.id);
  }
});

test("共通の相手は、どちらとも反応が登録されている別の分子だけ", () => {
  const list = C.commonPartners(R, "ch4", "h2");
  assert.ok(list.some((x) => x.other === "o2"), "メタンと水素は、どちらも酸素と反応する");
  for (const a of M) for (const b of M) {
    if (a.id >= b.id) continue;
    for (const x of C.commonPartners(R, a.id, b.id)) {
      assert.notEqual(x.other, a.id); assert.notEqual(x.other, b.id);
      assert.ok(x.ra.pair.includes(a.id) && x.ra.pair.includes(x.other));
      assert.ok(x.rb.pair.includes(b.id) && x.rb.pair.includes(x.other));
    }
  }
});

test("同じ元素・ちがう元素", () => {
  assert.deepEqual(C.sharedElements("H2O", "CO2"), { both: ["O"], onlyA: ["H"], onlyB: ["C"] });
  assert.deepEqual(C.sharedElements("He", "NaCl").both, []);
});

test("タイプの関係：入れかえても同じで、全部の組に1つある", () => {
  const T = load("types");
  for (const a of T.types) for (const b of T.types) {
    const k = C.relationKey(a.key, b.key);
    assert.equal(k, C.relationKey(b.key, a.key));
    assert.equal(T.relations.filter((r) => r.diff === k).length, 1);
    assert.deepEqual(C.rareFor(T.rare, a.mol, b.mol), C.rareFor(T.rare, b.mol, a.mol));
  }
  assert.equal(C.relationKey("++--", "+-+-"), "=xx=");
});

test("どの2つの組み合わせでも、相性の中身がそろっている", () => {
  const tiers = { reaction: 0, common: 0, elements: 0, none: 0 };
  for (const a of M) for (const b of M) {
    const c = C.compat(a, b, R);
    tiers[c.tier]++;
    assert.equal(c.same, a.id === b.id);
    if (c.same) assert.deepEqual(c.common, []);
    if (c.noble) assert.ok(a.noble || b.noble);
  }
  assert.ok(tiers.reaction > 0 && tiers.common > 0 && tiers.elements > 0);
});
