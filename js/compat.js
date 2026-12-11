/* 2つの分子の「相性」を、データにあることだけから組み立てる（画面と Node のテストの両方から使う）。
 *
 * 出すのは次の順で、上にあるものほど優先する。どれも data/ にある事実か、化学式から数えられることだけ。
 *   1. 2つの分子の、出典つきで登録された反応
 *   2. 共通の相手：どちらとも反応する（登録がある）3つ目の分子
 *   3. 同じ元素：どちらの化学式にも入っている元素
 * 化学的な性質と性格は結びつけない。「目印の近さ」は診断用の目印どうしの近さで、化学の相性ではない。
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

  // 診断用の目印どうしの近さ（%）と、軸ごとの差（0〜2）。logic.js の一致度と同じ式。
  function markerCloseness(axesA, axesB, K) {
    var d = 0, per = [];
    for (var i = 0; i < axesA.length; i++) { var x = (axesA[i] - axesB[i]) / K; per.push(Math.abs(x)); d += x * x; }
    return { sim: Math.round(100 * (1 - Math.sqrt(d) / (2 * Math.sqrt(axesA.length)))), per: per };
  }

  // 相性画面に出すものをまとめる。me・friend は分子、R は反応の配列、K は目印の刻み。
  function compat(me, friend, R, K) {
    var same = me.id === friend.id;
    var out = {
      same: same,
      reaction: reactionFor(R, me.id, friend.id),
      common: same ? [] : commonPartners(R, me.id, friend.id),
      elements: sharedElements(me.formula, friend.formula),
      atoms: [atomCount(me.formula), atomCount(friend.formula)],
      markers: markerCloseness(me.axes, friend.axes, K),
      noble: me.noble ? me : friend.noble ? friend : null
    };
    out.tier = out.reaction ? "reaction" : out.common.length ? "common" : out.elements.both.length ? "elements" : "none";
    return out;
  }

  var api = { parseFormula: parseFormula, atomCount: atomCount, reactionFor: reactionFor, partnersOf: partnersOf,
    commonPartners: commonPartners, sharedElements: sharedElements, markerCloseness: markerCloseness, compat: compat };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BunshinCompat = api;
})(this);
