/* 診断の計算（画面と Node の両方から使う）。
 * 回答（5段階）→ 軸ごとの傾向 → 各分子の目印との距離 → 近い順の並び、を決める。
 * 距離は整数で計算するので、Python の再実装（scripts/diagnosis.py）と完全に同じ順位になる。
 *
 * 質問は { q, a: [[左の答え, 向き], [右の答え, 逆向き]] }。回答 p は 0〜4 で、
 *   0 = 左の答えにとても近い、1 = やや近い、2 = どちらともいえない、3 = 右にやや近い、4 = 右にとても近い。
 * 重みは WEIGHTS[p]（+2, +1, 0, −1, −2）で、左の答えの向きに掛ける。
 */
(function (root) {
  "use strict";

  var WEIGHTS = [2, 1, 0, -1, -2], W = 2;

  function gcd(a, b) { while (b) { var t = b; b = a % b; a = t; } return a; }

  // 戻り値: 軸ごとの合計 sum（−W·count 〜 +W·count）と、その軸を動かす質問の数 count
  function tally(questions, picks, nAxes) {
    var sum = [], count = [];
    for (var i = 0; i < nAxes; i++) { sum.push(0); count.push(0); }
    questions.forEach(function (q, qi) {
      var w = WEIGHTS[picks[qi]];
      q.a[0][1].forEach(function (x, i) { if (x) { sum[i] += w * x; count[i]++; } });
    });
    return { sum: sum, count: count };
  }

  // 軸ごとの傾向（-1〜1）。表示用。
  function tendency(t) {
    return t.sum.map(function (s, i) { return t.count[i] ? s / (W * t.count[i]) : 0; });
  }

  // 分子の目印 axes（傾向 × K の整数）と回答の傾向の距離の2乗を、(K·L·W)^2 倍した整数で返す
  // （L は軸ごとの質問数の最小公倍数）。小数を使わないので、どの環境でも同じ順位になる。
  function scale(t) {
    return t.count.reduce(function (l, c) { c = c || 1; return l / gcd(l, c) * c; }, 1);
  }
  function dist(axes, t, L, K) {
    var d = 0;
    for (var i = 0; i < axes.length; i++) {
      var c = t.count[i] || 1, x = axes[i] * L * W - t.sum[i] * (L / c) * K;
      d += x * x;
    }
    return d;
  }

  // 同じ距離の分子は、回答の並びで決まる順に並べる（同じ回答なら必ず同じ結果）。
  function tieKey(h, i) { return Math.imul(h ^ (i + 1), 2654435761) >>> 0; }
  // 32 ビットに収めながら作るので、質問が何問になっても JS と Python で同じ値になる
  function pickHash(picks) { var h = 0; picks.forEach(function (p) { h = (Math.imul(h, 5) + p) >>> 0; }); return h; }

  // 一致度（%）：距離0で100、いちばん遠い（各軸が端と端）で0。
  function similarity(d, L, K, nAxes) {
    return Math.round(100 * (1 - Math.sqrt(d) / (K * L * W) / (2 * Math.sqrt(nAxes))));
  }

  // K: 分子の目印の刻み（axes = 傾向 × K）
  function rank(molecules, questions, picks, nAxes, K) {
    var t = tally(questions, picks, nAxes), L = scale(t), h = pickHash(picks);
    return molecules.map(function (m, i) {
      var d = dist(m.axes, t, L, K);
      return { m: m, d: d, k: tieKey(h, i), sim: similarity(d, L, K, nAxes) };
    }).sort(function (a, b) { return a.d - b.d || a.k - b.k; });
  }

  // 16タイプのキー（"++--" のように、軸の順に + / - を並べる）。軸の合計が正なら +、負なら -。
  // 合計が0のときは、その軸を動かす質問のうち、最初に「どちらとも」以外を選んだ質問の向きに従う。
  // 全部「どちらとも」なら +。順位の計算（rank）には関係しない。
  function typeKey(questions, picks, nAxes) {
    var t = tally(questions, picks, nAxes), key = "";
    for (var i = 0; i < nAxes; i++) {
      var s = t.sum[i];
      for (var qi = 0; s === 0 && qi < questions.length; qi++) {
        var x = questions[qi].a[0][1][i];
        if (x) s = WEIGHTS[picks[qi]] * x;
      }
      key += s < 0 ? "-" : "+";
    }
    return key;
  }

  // 診断の結果に出す分子。人に重ねると悪口に見える分子（noResult）は、図鑑や反応には残し、結果にだけ出さない。
  function candidates(molecules) { return molecules.filter(function (m) { return !m.noResult; }); }

  var api = { typeKey: typeKey, candidates: candidates, WEIGHTS: WEIGHTS, W: W, tally: tally, tendency: tendency, rank: rank, similarity: similarity, pickHash: pickHash, tieKey: tieKey };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Bunshin = api;
})(this);
