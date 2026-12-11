/* 分子図鑑の検索：名前・英語名・化学式・元素記号で、その場で絞りこむ。 */
(function () {
  "use strict";
  var q = document.getElementById("q"), items = [].slice.call(document.querySelectorAll("#grid li"));
  var count = document.getElementById("count"), none = document.getElementById("none");
  // 全角の英数字を半角に、下つき数字をふつうの数字に直してから比べる
  function norm(s) {
    return s.replace(/[０-９Ａ-Ｚａ-ｚ]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0xFEE0); })
      .replace(/[₀-₉]/g, function (c) { return String(c.charCodeAt(0) - 0x2080); }).trim();
  }
  var chips = [].slice.call(document.querySelectorAll(".chip")), cat = "";
  function setCat(c) {
    cat = chips.some(function (b) { return b.dataset.c === c; }) ? c : "";
    chips.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.c === cat)); });
  }
  chips.forEach(function (b) { b.addEventListener("click", function () { setCat(b.dataset.c); apply(); }); });
  function apply() {
    var raw = norm(q.value), low = raw.toLowerCase(), shown = 0;
    // 「Na」「Cl」のように元素記号そのものなら、その元素を含む分子だけを出す（大文字小文字を区別する。
    // 名前の一部としても探すと、Na で「calcium carbonate」まで出てしまうため）
    function has(li) { return (" " + li.dataset.e + " ").indexOf(" " + raw + " ") >= 0; }
    var element = /^[A-Z][a-z]?$/.test(raw) && items.some(has);
    items.forEach(function (li) {
      var hit = (!cat || li.dataset.c === cat) && (!low || (element ? has(li) : li.dataset.k.indexOf(low) >= 0));
      li.hidden = !hit; if (hit) shown++;
    });
    var label = cat ? chips.filter(function (b) { return b.dataset.c === cat; })[0].firstChild.textContent.trim() + "の中で、" : "";
    count.textContent = label + (low ? (element ? "元素 " + raw + " を含む分子が " : "「" + raw + "」で ") + shown + "種見つかりました。" : shown + "種を表示しています。");
    none.hidden = shown > 0;
  }
  q.addEventListener("input", apply);
  var init = new URLSearchParams(location.search).get("q");
  if (init) { q.value = init; }
  setCat(new URLSearchParams(location.search).get("c") || "");
  apply();
})();
