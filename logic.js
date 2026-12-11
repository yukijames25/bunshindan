/* 診断の計算（画面と Node の両方から使う）。
 * 回答の傾向 → 各分子との距離 → 近い順の並び、を決める。
 * 距離は整数で計算するので、Python の再実装（tests/test_logic.py）と完全に同じ順位になる。
 */
(function (root) {
  "use strict";

  function gcd(a, b) { while (b) { var t = b; b = a % b; a = t; } return a; }

  // answers: 選んだ答えのベクトルの配列（例 [[1,0,0,0], [0,1,-1,0], ...]）
  // 戻り値: 軸ごとの合計 sum と、その軸を動かした回答数 count
  function tally(answers, nAxes) {
    var sum = [], count = [];
    for (var i = 0; i < nAxes; i++) { sum.push(0); count.push(0); }
    answers.forEach(function (v) {
      v.forEach(function (x, i) { if (x) { sum[i] += x; count[i]++; } });
    });
    return { sum: sum, count: count };
  }

  // 軸ごとの傾向（-1〜1）。表示用。
  function tendency(t) {
    return t.sum.map(function (s, i) { return t.count[i] ? s / t.count[i] : 0; });
  }

  // 分子の目印 axes（傾向 × K の整数）と回答の傾向の距離の2乗を、(K·L)^2 倍した整数で返す
  // （L は軸ごとの回答数の最小公倍数）。小数を使わないので、どの環境でも同じ順位になる。
  function scale(t) {
    return t.count.reduce(function (l, c) { c = c || 1; return l / gcd(l, c) * c; }, 1);
  }
  function dist(axes, t, L, K) {
    var d = 0;
    for (var i = 0; i < axes.length; i++) {
      var c = t.count[i] || 1, x = axes[i] * L - t.sum[i] * (L / c) * K;
      d += x * x;
    }
    return d;
  }

  // 同じ距離の分子は、回答の並びで決まる順に並べる（同じ回答なら必ず同じ結果）。
  function tieKey(h, i) { return Math.imul(h ^ (i + 1), 2654435761) >>> 0; }
  // 32 ビットに収めながら作るので、質問が何問になっても JS と Python で同じ値になる
  function pickHash(picks) { var h = 0; picks.forEach(function (p) { h = (Math.imul(h, 2) + (p ? 1 : 0)) >>> 0; }); return h; }

  // 一致度（%）：距離0で100、いちばん遠い（各軸が端と端）で0。
  function similarity(d, L, K, nAxes) {
    return Math.round(100 * (1 - Math.sqrt(d) / (K * L) / (2 * Math.sqrt(nAxes))));
  }

  // K: 分子の目印の刻み（axes = 傾向 × K）
  function rank(molecules, answers, picks, nAxes, K) {
    var t = tally(answers, nAxes), L = scale(t), h = pickHash(picks);
    return molecules.map(function (m, i) {
      var d = dist(m.axes, t, L, K);
      return { m: m, d: d, k: tieKey(h, i), sim: similarity(d, L, K, nAxes) };
    }).sort(function (a, b) { return a.d - b.d || a.k - b.k; });
  }

  var api = { tally: tally, tendency: tendency, rank: rank, similarity: similarity, pickHash: pickHash, tieKey: tieKey };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Bunshin = api;
})(this);
