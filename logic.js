/* 診断の計算（画面と Node の両方から使う）。
 * 回答（5段階）→ 軸ごとの傾向 → 16タイプのどれか、を決める。分身の分子は、タイプごとに data/types.json で決めてある。
 * Python の再実装（scripts/diagnosis.py）と同じ結果になることをテストで確かめる。
 *
 * 質問は { q, a: [[左の答え, 向き], [右の答え, 逆向き]] }。回答 p は 0〜4 で、
 *   0 = 左の答えにとても近い、1 = やや近い、2 = どちらともいえない、3 = 右にやや近い、4 = 右にとても近い。
 * 重みは WEIGHTS[p]（+2, +1, 0, −1, −2）で、左の答えの向きに掛ける。
 */
(function (root) {
  "use strict";

  var WEIGHTS = [2, 1, 0, -1, -2], W = 2;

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

  // 16タイプのキー（"++--" のように、軸の順に + / - を並べる）。軸の合計が正なら +、負なら -。
  // 合計が0のときは、その軸を動かす質問のうち、最初に「どちらとも」以外を選んだ質問の向きに従う。
  // 全部「どちらとも」なら +。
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

  var api = { typeKey: typeKey, WEIGHTS: WEIGHTS, W: W, tally: tally, tendency: tendency };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Bunshin = api;
})(this);
