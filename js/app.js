/* ぶんしんだん：診断の画面（質問 → 演出 → 結果 → なぜこの分子？ → 友だちとの反応）。
 * 計算は logic.js、2つの分子の相性は js/compat.js。回答はこの端末の中だけで使い、どこにも送らない。
 */
(function () {
  "use strict";
  var $ = function (i) { return document.getElementById(i); };
  var B = window.Bunshin, C = window.BunshinCompat;
  var Q = [], AX = [], M = [], R = [], E = {}, TY = {}, REL = {}, RARE = [], cur = 0, pick = [];
  var params = new URLSearchParams(location.search);
  var partner = (params.get("a") || "").trim().toLowerCase() || null;   // 友だちの分子（共有リンクから）
  var pairB = (params.get("b") || "").trim().toLowerCase() || null;     // 2つの分子を並べて見るリンク（?a=&b=）
  var shownAt = 0, revealTimer = null;
  var STORE = "bunshindan-picks-v3";
  var GUARD = 160;   // ミリ秒。ダブルタップ（ふるえ）は防ぎ、急いで答える人のタップは落とさない長さ
  var calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fml(f) { return esc(f).replace(/(\d+)/g, "<sub>$1</sub>"); }
  // 分身の分子から、そのタイプを引く（16種の分子だけ。古いリンクのほかの分子では null）
  function typeOf(id) { for (var k in TY) if (TY[k].mol === id) return TY[k]; return null; }
  function byId(id) { for (var i = 0; i < M.length; i++) if (M[i].id === id) return M[i]; return null; }
  function side(s) { return s.map(function (x) { return (x[0] > 1 ? x[0] : "") + fml(x[1]); }).join(" + "); }
  function decode(u) { try { return decodeURIComponent(u); } catch (e) { return u; } }
  function srcText(u) { return decode(u.replace(/^https:\/\//, "")); }
  function srcLink(u) { return '<p class="src">出典：<a href="' + esc(u) + '" target="_blank" rel="noopener">' + esc(srcText(u)) + "</a></p>"; }
  function pageUrl(id) { return "m/" + encodeURIComponent(id) + "/"; }
  function molLink(m) { return '<a href="' + pageUrl(m.id) + '">' + esc(m.ja) + "</a>（" + fml(m.formula) + "）"; }
  function tile(m, who) {
    return '<a class="mtile" href="' + pageUrl(m.id) + '"><small>' + esc(who) + '</small><img src="img/mol/' + esc(m.id) + '.svg" width="180" height="120" alt="">' +
      "<b>" + fml(m.formula) + "</b><span>" + esc(m.ja) + "</span></a>";
  }

  /* ---------- 質問 ---------- */
  // 5段階の答え方。左の答え（a[0]）と右の答え（a[1]）のどちらにどれくらい近いかを選ぶ。
  var LV = [["とても近い", 0], ["やや近い", 0], ["どちらともいえない", -1], ["やや近い", 1], ["とても近い", 1]];
  function levelLabel(q, k) { var l = LV[k]; return l[1] < 0 ? l[0] : "「" + q.a[l[1]][0] + "」に" + l[0]; }

  function choose(idx, k) {
    // ダブルタップで次の質問まで答えてしまわないよう、表示直後の入力と古い質問への入力は無視する
    if (idx !== cur || cur >= Q.length || Date.now() - shownAt < GUARD) return;
    pick[cur] = k; cur++;
    history.pushState({ q: cur }, "");
    if (cur >= Q.length) finish(true); else render(true);
  }

  function render(focus) {
    var q = Q[cur], idx = cur;
    $("pbar").style.width = ((cur + 1) / Q.length * 100) + "%";
    $("qn").textContent = "Q" + (cur + 1) + " / " + Q.length;
    $("qt").textContent = q.q;
    $("prog").setAttribute("aria-valuemax", Q.length);
    $("prog").setAttribute("aria-valuenow", cur + 1);
    var h = '<div class="poles" aria-hidden="true"><p class="pole l">' + esc(q.a[0][0]) + '</p><p class="pole r">' + esc(q.a[1][0]) + '</p></div><div class="scale" role="group" aria-labelledby="qt">';
    LV.forEach(function (l, k) {
      var was = pick[cur] === k;
      h += '<button class="lv lv' + k + (was ? " was" : "") + '" type="button" data-k="' + k + '" aria-label="' + esc(levelLabel(q, k)) + (was ? "（前に選んだ答え）" : "") + '"><i></i><span>' + esc(l[1] < 0 ? "どちらとも" : l[0]) + "</span></button>";
    });
    $("opts").innerHTML = h + "</div>";
    [].forEach.call($("opts").querySelectorAll(".lv"), function (b) { b.onclick = function () { choose(idx, +b.dataset.k); }; });
    $("hint").hidden = false;
    $("back").hidden = cur === 0;
    $("last").hidden = cur !== 0 || !saved();
    shownAt = focus ? Date.now() : 0;   // 開いた直後の1問目は、待たずに押せる
    if (focus) { $("live").textContent = "Q" + (cur + 1) + " / " + Q.length; $("qt").focus({ preventScroll: true }); }
  }

  // 数字キー 1〜5 でも答えられる
  document.addEventListener("keydown", function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey || $("quiz").hidden || !Q.length) return;
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    var k = "12345".indexOf(e.key);
    if (k >= 0 && e.key.length === 1) { e.preventDefault(); choose(cur, k); }
  });

  /* ---------- 前回の結果（この端末の中にだけ覚えておく） ---------- */
  function saved() {
    try {
      var p = JSON.parse(localStorage.getItem(STORE) || "null");
      if (Array.isArray(p) && p.length === Q.length && p.every(function (x) { return x >= 0 && x <= 4 && x === Math.floor(x); })) return p;
    } catch (e) { /* 保存できない設定のブラウザでは、覚えないだけ */ }
    return null;
  }
  function save() { try { localStorage.setItem(STORE, JSON.stringify(pick.slice(0, Q.length))); } catch (e) { /* 同上 */ } }

  /* ---------- 結果が出るまでの演出 ---------- */
  function finish(animate) {
    var ty = TY[B.typeKey(Q, pick, AX.length)], t = B.tendency(B.tally(Q, pick, AX.length));
    save();
    $("quiz").hidden = true; $("back").hidden = true; $("hint").hidden = true;
    if (!animate || calm) { show(ty, t); return; }
    reveal(ty, t);
  }

  function reveal(ty, t) {
    var box = $("reveal"), done = false, started = Date.now(), n = 0;
    function end() {
      if (done) return; done = true;
      clearInterval(revealTimer); revealTimer = null;
      box.hidden = true; show(ty, t);
    }
    var others = Object.keys(TY).filter(function (k) { return k !== ty.key; });
    $("vbars").innerHTML = AX.map(function (ax, i) {
      return '<div class="vbar"><span>' + esc(ax.pos) + '</span><div class="bar"><i class="you" style="left:50%" data-to="' + pos(t[i]) + '"></i></div><span>' + esc(ax.neg) + "</span></div>";
    }).join("");
    $("vformula").textContent = "？";
    box.classList.remove("boil"); delete box.dataset.found;
    $("vhakase").src = "img/hakase/hakase-hmm.webp";
    $("vhead").innerHTML = "うーむ。<br>分身をさがしておる…";
    $("vstep").textContent = "回答の傾向をまとめています…";
    $("live").textContent = "分身をさがしています。";
    box.hidden = false; box.scrollIntoView({ behavior: "smooth", block: "start" });
    $("skip").onclick = end;
    // 1) 4つの軸の位置が決まる → 2) 分子の化学式がぱらぱら切りかわる → 3) 結果
    setTimeout(function () { [].forEach.call($("vbars").querySelectorAll(".you"), function (el, i) { setTimeout(function () { el.style.left = el.dataset.to; }, i * 180); }); }, 60);
    revealTimer = setInterval(function () {
      var ms = Date.now() - started;
      if (ms > 2600) { end(); return; }
      if (ms > 2000 && !box.dataset.found) {
        box.dataset.found = "1";
        $("vhakase").src = "img/hakase/hakase-laugh.webp";
        $("vhead").textContent = "見つかったぞ！";
      }
      if (ms > 1000) {
        box.classList.add("boil");
        $("vstep").textContent = "16タイプの分身と見くらべています…";
        $("vformula").innerHTML = fml(byId(TY[others[n++ % others.length]].mol).formula);
      }
    }, 110);
  }

  /* ---------- 結果 ---------- */
  // 傾向の言い方（-1〜1）
  function lean(v, ax) {
    var w = Math.abs(v);
    if (w < 0.1) return "まんなか";
    return (w >= 0.7 ? "とても" : w >= 0.35 ? "" : "少し") + '<span class="nw">' + esc(v > 0 ? ax.pos : ax.neg) + "寄り</span>";
  }
  function pos(v) { return ((1 - v) / 2 * 100).toFixed(1) + "%"; }

  // X の文字数は、日本語など（全角）が2、URL が23で数えて 280 まで
  function xLength(s) {
    var n = 23;
    for (var i = 0; i < s.length; i++) n += s.charCodeAt(i) > 0x10ff ? 2 : 1;
    return n;
  }

  function show(ty, t) {
    var me = byId(ty.mol);
    $("more").open = false;
    $("rtype").textContent = ty.name;
    $("rline").textContent = ty.line;
    $("raru").innerHTML = ty.aru.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("");
    $("rgood").textContent = ty.good;
    $("rbad").textContent = ty.bad;
    $("rnick").textContent = ty.nick;
    $("rochi").textContent = ty.ochi;
    $("rformula").innerHTML = fml(me.formula);
    $("rname").textContent = me.ja;
    $("rno").textContent = "PubChem No." + me.cid;
    $("rstruct").src = "img/mol/" + me.id + ".svg";
    $("rstruct").alt = me.ja + "の構造の絵";
    var atoms = C.parseFormula(me.formula);
    $("relems").innerHTML = Object.keys(atoms).map(function (k) {
      var e = E[k];
      return '<div class="el"><small>' + e.number + "</small><b>" + esc(k) + "</b><span>" + esc(e.ja) + "</span><em>×" + atoms[k] + "</em></div>";
    }).join("");
    $("rfact").textContent = me.fact;
    $("rpage").href = pageUrl(me.id);
    $("rsrc").href = me.src; $("rsrc").textContent = srcText(me.src);
    $("rtags").innerHTML = t.map(function (v, i) {
      return "<li>" + (Math.abs(v) < 0.1 ? esc(AX[i].pos) + "と" + esc(AX[i].neg) + "のまんなか" : esc(v > 0 ? AX[i].pos : AX[i].neg)) + "</li>";
    }).join("");
    $("result").hidden = false; $("more").hidden = false;
    $("result").classList.remove("pop"); void $("result").offsetWidth; $("result").classList.add("pop");
    showWhy(ty, t); showReaction(me); showPartners(me);

    // 共有するのは分子ページ（SNS に分子の絵つきのカードが出る）。入るのは分子の ID だけ。
    var base = location.href.split(/[?#]/)[0];
    var url = new URL(pageUrl(me.id) + "?from=share", base).href;
    var tail = "わたしと混ぜたら何が起きる？", tag = "\n#ぶんしんだん";
    var head = "ぶんしんだんの結果、わたしは「" + ty.name + "」。", mine = "分身は「" + ty.nick + "」でした。";
    var plain = head + ty.line + mine;
    // X に入りきらないときは、ひとことを省く
    if (xLength(plain + "\n" + tail + tag) > 280) plain = head + mine;
    $("share").href = "https://x.com/intent/post?text=" + encodeURIComponent(plain + "\n" + tail + tag) + "&url=" + encodeURIComponent(url);
    $("copy").dataset.url = url; $("copy").dataset.text = plain + tail;
    $("shareBox").hidden = false; $("copied").textContent = "";
    $("live").textContent = "結果が出ました。あなたのタイプは、" + ty.name + "。分身は、" + ty.nick + "です。";
    $("result").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
    $("result").focus({ preventScroll: true });
  }

  /* ---------- 軸のチャート（8方向のレーダー） ---------- */
  // 4つの軸それぞれの両はしを、向かい合う方向に置く。外側ほど、その向きに寄っている。
  function chart(you) {
    var W = 340, H = 300, cx = 170, cy = 150, Rr = 92, n = AX.length, dirs = [];
    for (var i = 0; i < 2 * n; i++) {
      var ang = (-90 + i * 180 / n) * Math.PI / 180, ax = AX[i % n], posSide = i < n;
      dirs.push({ x: Math.cos(ang), y: Math.sin(ang), label: posSide ? ax.pos : ax.neg, you: (1 + (posSide ? 1 : -1) * you[i % n]) / 2 });
    }
    function pt(d, r) { return (cx + d.x * Rr * r).toFixed(1) + "," + (cy + d.y * Rr * r).toFixed(1); }
    function poly(key) { return dirs.map(function (d) { return pt(d, Math.max(0.04, d[key])); }).join(" "); }
    var s = '<svg class="radar" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + "あなたの回答の傾向を、4つの軸で表した図" + '">';
    [0.5, 1].forEach(function (r) { s += '<polygon class="ring" points="' + dirs.map(function (d) { return pt(d, r); }).join(" ") + '"/>'; });
    dirs.forEach(function (d) { s += '<line class="spoke" x1="' + cx + '" y1="' + cy + '" x2="' + pt(d, 1).replace(",", '" y2="') + '"/>'; });
    s += '<polygon class="py" points="' + poly("you") + '"/>';
    dirs.forEach(function (d) {
      var lx = cx + d.x * (Rr + 12), ly = cy + d.y * (Rr + 14) + 4;
      var anchor = Math.abs(d.x) < 0.3 ? "middle" : d.x > 0 ? "start" : "end";
      s += '<text x="' + lx.toFixed(1) + '" y="' + ly.toFixed(1) + '" text-anchor="' + anchor + '">' + esc(d.label) + "</text>";
    });
    return s + "</svg>";
  }

  // 「なぜこのタイプ？」：4つの傾向とタイプの関係、軸にかかわる回答、となりのタイプ
  function showWhy(ty, t) {
    var sides = AX.map(function (ax, i) { return ty.key[i] === "+" ? ax.pos : ax.neg; });
    $("wsum").textContent = "あなたの答えは「" + sides.join("・") + "」寄りだったので、16タイプの中の「" + ty.name + "」になりました。";
    $("wchart").innerHTML = chart(t);
    $("waxes").innerHTML = AX.map(function (ax, i) {
      var moved = [], asked = 0;
      Q.forEach(function (q, qi) {
        var x = q.a[0][1][i]; if (!x) return; asked++;
        var w = B.WEIGHTS[pick[qi]] * x;
        moved.push("<li>Q" + (qi + 1) + " " + esc(levelLabel(q, pick[qi])) + " → " + (w ? esc(w > 0 ? ax.pos : ax.neg) + (Math.abs(w) > 1 ? "に強く" : "に少し") : "動かさない") + "</li>");
      });
      return '<div class="ax"><div class="axh"><span>' + esc(ax.pos) + "</span><b>" + lean(t[i], ax) + "</b><span>" + esc(ax.neg) + "</span></div>" +
        '<div class="bar"><i class="you" style="left:' + pos(t[i]) + '"></i></div>' +
        "<details><summary>この軸にかかわる回答（" + asked + "問）</summary><ul>" + moved.join("") + "</ul></details></div>";
    }).join("");
    // いちばんまんなかに近い軸だけを反対にすると、答えが少し変わったときになりやすいタイプになる
    var w = 0; t.forEach(function (v, i) { if (Math.abs(v) < Math.abs(t[w])) w = i; });
    var near = TY[ty.key.split("").map(function (c, i) { return i === w ? (c === "+" ? "-" : "+") : c; }).join("")];
    $("wnext").textContent = near.name + "：" + near.line;
    $("why").hidden = false;
  }

  /* ---------- 2人の相性 ---------- */
  // どちらも分身になる分子なら、タイプどうしの関係。古いリンクのほかの分子なら null
  function relation(a, b) {
    var ta = typeOf(a.id), tb = typeOf(b.id);
    if (!ta || !tb) return null;
    return { a: ta, b: tb, r: REL[C.relationKey(ta.key, tb.key)], rare: C.rareFor(RARE, a.id, b.id) };
  }
  function relationHtml(x, me, friend, whoA, whoB) {
    function person(t, who) { return '<div class="ptile"><small>' + esc(who) + "</small><b>" + esc(t.name) + "</b><span>" + esc(t.nick) + "</span></div>"; }
    return '<div class="pair">' + person(x.a, whoA) + '<span class="plus" aria-hidden="true">×</span>' + person(x.b, whoB) + "</div>" +
      '<p class="qn">2人の関係は</p><p class="rel">' + esc(x.r.name) + "</p>" +
      '<dl class="manual"><div><dt>2人のあるある</dt><dd>' + esc(x.r.aru) + "</dd></div><div><dt>うまくいくコツ</dt><dd>" + esc(x.r.tip) + "</dd></div></dl>" +
      (x.rare ? '<div class="rare"><p class="rare-h">レア！ 本物の化学反応がある2人</p><p>' + esc(x.rare.line) + "</p></div>" : "") +
      '<details class="chem"><summary>分身どうしを混ぜると？（化学の話）</summary>' + compatHtml(me, friend, whoA, whoB) + "</details>";
  }
  // X に貼る文。長すぎるときは、あるあるを省く（タイプのない分子どうしなら分子の名前だけ）
  function relationText(x, me, p) {
    if (!x) return "ぶんしんだんで、" + me.ja + "と" + p.ja + "を混ぜてみました。\n#ぶんしんだん";
    var head = "「" + x.a.name + "」と「" + x.b.name + "」の関係は、「" + x.r.name + "」でした。", tag = "\n#ぶんしんだん";
    return xLength(head + x.r.aru + tag) > 280 ? head + tag : head + x.r.aru + tag;
  }

  /* ---------- 2つの分子を混ぜると ---------- */
  function reactionHtml(r) {
    return '<p class="eq">' + side(r.lhs) + " → " + side(r.rhs) + '</p><p><span class="kind">' + esc(r.ja) + "｜" + esc(r.kind) + "</span></p>" +
      '<p class="fact">' + esc(r.note) + (r.needs ? "（" + esc(byId(r.needs).ja) + "も必要です）" : "") + "</p>" + srcLink(r.src);
  }
  function elementNames(list) { return list.map(function (k) { return esc(E[k].ja) + "（" + esc(k) + "）"; }).join("・"); }

  // me・friend の相性を HTML にする（whoA・whoB は「あなた」「友だち」などの呼び名）
  function compatHtml(me, friend, whoA, whoB) {
    var c = C.compat(me, friend, R), h = "";
    h += '<div class="mix' + (c.reaction && !calm ? " go" : "") + '">' + tile(me, whoA) + '<span class="plus" aria-hidden="true">＋</span>' + tile(friend, whoB) + "</div>";
    if (c.reaction) {
      h += '<h3 class="xt">反応します</h3>' + reactionHtml(c.reaction);
    } else {
      h += '<h3 class="xt">記録された反応はありません</h3><p class="eq">' + fml(me.formula) + " + " + fml(friend.formula) + " → ？</p>";
      if (c.noble) h += '<p class="fact">' + esc(c.noble.ja) + "は貴ガスの仲間で、ほとんど反応しません。おだやかな関係です。</p>" + srcLink("https://en.wikipedia.org/wiki/Chemically_inert");
      else h += '<p class="fact">このサイトに登録した反応の中には、この' + (c.same ? "分子どうし" : "2つの組み合わせ") + "の反応はありませんでした（登録がないだけで、反応しないという意味ではありません）。</p>";
    }
    if (c.common.length) {
      h += '<h3 class="xt">共通の相手（どちらとも反応する分子）</h3><ul class="clist">' + c.common.slice(0, 4).map(function (x) {
        var o = byId(x.other);
        return "<li><b>" + molLink(o) + "</b><br>" + esc(me.ja) + "とは「" + esc(x.ra.ja) + "」、" + esc(friend.ja) + "とは「" + esc(x.rb.ja) + "」</li>";
      }).join("") + "</ul>" + (c.common.length > 4 ? '<p class="note">ほかに ' + (c.common.length - 4) + "種あります。</p>" : "");
    }
    if (!c.same) {
      h += '<h3 class="xt">ふくまれる元素</h3><p class="fact">' +
        (c.elements.both.length ? "どちらにも " + elementNames(c.elements.both) + " が入っています。" : "同じ元素は入っていません。") +
        "原子の数は、" + esc(me.ja) + "が " + c.atoms[0] + "個、" + esc(friend.ja) + "が " + c.atoms[1] + "個です。</p>";
    }
    return h;
  }

  function showReaction(me) {
    var box = $("react"); box.hidden = true;
    var p = partner && byId(partner); if (!p) return;
    var x = relation(me, p);
    $("xhead").textContent = x ? "友だちとの相性" : "あなた（" + me.ja + "）と友だち（" + p.ja + "）を混ぜると";
    var link = location.href.split(/[?#]/)[0] + "?a=" + encodeURIComponent(p.id) + "&b=" + encodeURIComponent(me.id);
    $("xbody").innerHTML = (x ? relationHtml(x, me, p, "あなた", "友だち") : compatHtml(me, p, "あなた", "友だち")) +
      '<div class="acts"><a href="https://x.com/intent/post?text=' + encodeURIComponent(relationText(x, me, p)) + "&url=" + encodeURIComponent(link) + '" target="_blank" rel="noopener">𝕏 2人の結果をポスト</a></div>';
    box.hidden = false;
  }

  function showPartners(me) {
    var list = C.partnersOf(R, me.id);
    if (!list.length) {
      $("plist").innerHTML = '<p class="fact">登録した反応の中には、' + esc(me.ja) + "が出てくるものはありません。" + (me.noble ? "貴ガスなので、ほとんど反応しません。" : "") + "</p>";
    } else {
      $("plist").innerHTML = list.map(function (x) {
        var o = byId(x.other);
        return '<p class="fact pl"><b>' + (x.other === me.id ? "同じ分子どうし" : molLink(o)) + "</b>：「" + esc(x.r.ja) + "」" + esc(x.r.note) + "</p>";
      }).join("");
    }
    $("partners").hidden = false;
  }

  /* ---------- 画面の切りかえ ---------- */
  function showQuiz() {
    clearInterval(revealTimer); revealTimer = null;
    ["reveal", "result", "why", "react", "partners", "shareBox", "more"].forEach(function (i) { $(i).hidden = true; });
    $("more").open = false;
    $("quiz").hidden = false;
  }
  // ブラウザの「戻る」でも1問前に戻れるよう、答えるたびに履歴を1つ積む
  $("back").onclick = function () { if (cur > 0) history.back(); };
  window.addEventListener("popstate", function (e) {
    if (!Q.length) return;
    var q = e.state && typeof e.state.q === "number" ? e.state.q : 0;
    if (q >= Q.length && pick.length >= Q.length) { cur = Q.length; showQuiz(); finish(false); return; }
    cur = Math.min(q, Q.length - 1, pick.length); showQuiz(); render(true);
  });
  $("retry").onclick = function () { cur = 0; pick = []; history.pushState({ q: 0 }, ""); showQuiz(); render(true); $("quiz").scrollIntoView({ behavior: calm ? "auto" : "smooth" }); };
  $("last").onclick = function () { var p = saved(); if (!p) return; pick = p; cur = Q.length; history.pushState({ q: cur }, ""); finish(false); };
  $("copy").onclick = function () {
    var u = $("copy").dataset.url;
    var msg = ($("copy").dataset.text || "わたしと混ぜたら何が起きる？") + "\n" + u;
    function fallback() { $("copied").textContent = "このリンクを友だちに送ってください：" + u; }
    if (navigator.share) navigator.share({ title: "ぶんしんだん", text: $("copy").dataset.text || "わたしと混ぜたら何が起きる？", url: u }).catch(function () {});
    else if (navigator.clipboard) navigator.clipboard.writeText(msg).then(function () { $("copied").textContent = "結果とリンクをコピーしました。友だちに送ると、2人の分子の反応が見られます。"; }, fallback);
    else fallback();
  };

  /* ---------- 読みこみ ---------- */
  Promise.all(["molecules", "reactions", "elements", "questions", "types"].map(function (n) {
    return fetch("data/" + n + ".json").then(function (r) { if (!r.ok) throw new Error(n); return r.json(); });
  })).then(function (d) {
    M = d[0]; R = d[1]; d[2].forEach(function (e) { E[e.symbol] = e; });
    Q = d[3].questions; AX = d[3].axes;
    d[4].types.forEach(function (x) { TY[x.key] = x; });
    d[4].relations.forEach(function (x) { REL[x.diff] = x; }); RARE = d[4].rare;
    var p = partner && byId(partner), b = pairB && byId(pairB);
    if (p && b) {
      // 2つの分子を並べて見るリンク：診断しなくても、2つの反応が見られる
      var x = relation(b, p);
      $("pvhead").textContent = x ? "この2人の相性" : p.ja + "と" + b.ja + "を混ぜると";
      $("pvbody").innerHTML = (x ? relationHtml : function (_x, m, f, s, t) { return compatHtml(m, f, s, t); })(x, b, p, "ひとりめ", "ふたりめ");
      $("pairview").hidden = false;
    }
    if (p) { var pt = typeOf(p.id); $("invite").textContent = (pt ? "友だちは「" + pt.name + "」、分身は「" + pt.nick + "」でした。" : "友だちの分身は「" + p.ja + "」でした。") + "あなたも診断すると、2人の" + (pt ? "相性" : "反応") + "がわかります。"; $("invite").hidden = false; }
    else partner = null;
    history.replaceState({ q: 0 }, "");
    $("quiz").removeAttribute("aria-busy");
    render();
  }).catch(function () {
    $("qt").textContent = "データを読み込めませんでした。ページを開き直してください。";
    $("opts").innerHTML = ""; $("qn").textContent = ""; $("prog").hidden = true;
    $("quiz").removeAttribute("aria-busy");
  });
})();
