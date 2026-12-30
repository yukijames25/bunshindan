/* 2つの分子の「相性」を、データにあることだけから組み立てる（画面と Node のテストの両方から使う）。
 *
 * 出すのは次の順で、上にあるものほど優先する。どれも data/ にある事実か、化学式から数えられることだけ。
 *   1. 2つの分子の、出典つきで登録された反応
 *   2. 共通の相手：どちらとも反応する（登録がある）3つ目の分子
 *   3. 同じ元素：どちらの化学式にも入っている元素
 * これは分子の話だけ。2人の性格の相性は relationKey（4つの軸のどこが違うか）で決める。
 */
(function (root) {
  "use strict";

  // 化学式 → { 元素記号: 個数 }（scripts/chem.py の parse と同じ読み方）
  function parseFormula(f) {
    var t = f.match(/[A-Z][a-z]?|\(|\)|\d+/g) || [], st = [{}], i = 0;
    function add(o, k, v) { o[k] = (o[k] || 0) + v; }
    while (i < t.length) {
      var x = t[i], n = 1;
      if (x === "(") { st.push({}); }
      else if (x === ")") {
        var g = st.pop();
        if (/^\d+$/.test(t[i + 1] || "")) { n = +t[i + 1]; i++; }
        for (var k in g) add(st[st.length - 1], k, g[k] * n);
      } else {
        if (/^\d+$/.test(t[i + 1] || "")) { n = +t[i + 1]; i++; }
        add(st[st.length - 1], x, n);
      }
      i++;
    }
    return st[0];
  }

  function atomCount(f) { var a = parseFormula(f), n = 0; for (var k in a) n += a[k]; return n; }

  function reactionFor(R, a, b) {
    for (var i = 0; i < R.length; i++) {
      var p = R[i].pair;
      if ((p[0] === a && p[1] === b) || (p[0] === b && p[1] === a)) return R[i];
    }
    return null;
  }

  // id が出てくる反応と、その相手の分子 ID（同じ分子どうしの反応なら相手も id）
  function partnersOf(R, id) {
    return R.filter(function (r) { return r.pair.indexOf(id) >= 0; })
      .map(function (r) { return { r: r, other: r.pair[0] === id ? r.pair[1] : r.pair[0] }; });
  }

  // a とも b とも反応する（登録がある）3つ目の分子
  function commonPartners(R, a, b) {
    var pa = {}, out = [];
    partnersOf(R, a).forEach(function (x) { if (x.other !== a && x.other !== b) pa[x.other] = x.r; });
    partnersOf(R, b).forEach(function (x) { if (pa[x.other] && x.other !== a && x.other !== b) out.push({ other: x.other, ra: pa[x.other], rb: x.r }); });
    return out;
  }

  function sharedElements(fa, fb) {
    var a = parseFormula(fa), b = parseFormula(fb), both = [], onlyA = [], onlyB = [];
    Object.keys(a).forEach(function (k) { (b[k] ? both : onlyA).push(k); });
    Object.keys(b).forEach(function (k) { if (!a[k]) onlyB.push(k); });
    return { both: both, onlyA: onlyA, onlyB: onlyB };
  }

  // 2つのタイプのキー（例 "++--"）で、軸ごとに同じなら "="、違えば "x"。data/types.json の relations の diff と対応する
  function relationKey(a, b) {
    return a.split("").map(function (c, i) { return c === b[i] ? "=" : "x"; }).join("");
  }

  // 分身どうしに、特別な一文がある組（順番は問わない）。なければ null
  function rareFor(list, a, b) { return reactionFor(list, a, b); }

  // 相性画面に出すものをまとめる。me・friend は分子、R は反応の配列。
  function compat(me, friend, R) {
    var same = me.id === friend.id;
    var out = {
      same: same,
      reaction: reactionFor(R, me.id, friend.id),
      common: same ? [] : commonPartners(R, me.id, friend.id),
      elements: sharedElements(me.formula, friend.formula),
      atoms: [atomCount(me.formula), atomCount(friend.formula)],
      noble: me.noble ? me : friend.noble ? friend : null
    };
    out.tier = out.reaction ? "reaction" : out.common.length ? "common" : out.elements.both.length ? "elements" : "none";
    return out;
  }

  var api = { parseFormula: parseFormula, atomCount: atomCount, reactionFor: reactionFor, partnersOf: partnersOf,
    commonPartners: commonPartners, sharedElements: sharedElements, compat: compat, relationKey: relationKey, rareFor: rareFor };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BunshinCompat = api;
})(this);
