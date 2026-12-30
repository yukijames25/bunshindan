"""data/ から、検索エンジンや SNS にも中身が見える静的ページを作る。

作るもの（どれも data/ が同じなら毎回同じ内容になる）:
- m/<分子ID>/index.html   分子ごとのページ（結果の共有先。OGP つき）
- zukan/index.html         分子図鑑（一覧と検索）
- sitemap.xml / robots.txt
- sw.js                    Service Worker（オフライン用。保存するファイルの一覧と、中身から決まる版の名前が入る）

使い方: python scripts/build.py   （ライブラリ不要）
CI では、作り直しても差分が出ないこと（作り忘れがないこと）を確かめる。
"""
import hashlib
import html
import json
import pathlib
import re
import shutil
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from chem import parse  # noqa: E402

SITE_URL = "https://yukijames25.github.io/bunshindan/"
SITE_NAME = "ぶんしんだん"
INERT_SRC = "https://en.wikipedia.org/wiki/Chemically_inert"
# 図鑑の分け方（身近な場面でのくくり。化学の正式な分類ではない）
CATEGORIES = [
    ("gas", "気体"), ("metal", "金属・単体"), ("mineral", "鉱物・塩"), ("acid", "酸・アルカリ"), ("food", "食べもの・飲みもの"),
    ("scent", "香り"), ("color", "色・光"), ("body", "からだ・ビタミン"), ("med", "くすり"), ("fuel", "燃料・素材"),
]
CAT_LABEL = dict(CATEGORIES)


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def esc(s):
    return html.escape(str(s), quote=True)


def fml(formula):
    """H2O → H<sub>2</sub>O"""
    return re.sub(r"(\d+)", r"<sub>\1</sub>", esc(formula))


def fml_text(formula):
    """H2O → H₂O（title や description 用。タグを使えない場所）"""
    return formula.translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def src_text(url):
    return urllib.parse.unquote(re.sub(r"^https://", "", url))


def side(s):
    return " + ".join((str(c) if c > 1 else "") + fml(f) for c, f, _n in s)


def side_text(s):
    return " + ".join((str(c) if c > 1 else "") + fml_text(f) for c, f, _n in s)


def layout(*, title, description, path, depth, body, og_image, og_type="article", extra_head=""):
    up = "../" * depth
    canonical = SITE_URL + path
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#fffdf2">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(SITE_URL + og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}icons/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}icons/icon-192.png">
<link rel="manifest" href="{up}manifest.webmanifest">
<link rel="stylesheet" href="{up}css/style.css">
{extra_head}</head>
<body class="static">
<a class="skip" href="#main">本文へ進む</a>
<header class="wrap top">
<p class="brand"><a href="{up}">ぶんしんだん</a></p>
<nav aria-label="サイト内"><a href="{up}">診断する</a><a href="{up}zukan/">分子図鑑</a></nav>
</header>
<main class="wrap" id="main">
{body}
</main>
<footer>
<p>分子と反応は、実在するものだけを出典つきで載せています。化学式は <a href="https://pubchem.ncbi.nlm.nih.gov/">PubChem</a> と照合しています。<br>診断の回答はどこにも送られません。</p>
</footer>
<script>if("serviceWorker" in navigator)navigator.serviceWorker.register("{up}sw.js")</script>
</body>
</html>
"""


def source_html(x):
    """出典のリンクと、根拠にした原文（あれば）。ウィキペディアは確かめた版へのリンクもつける。"""
    out = f'<p class="src">出典：<a href="{esc(x["src"])}" rel="noopener">{esc(src_text(x["src"]))}</a>'
    m = re.match(r"^https://([a-z]+)\.wikipedia\.org/wiki/([^#?]+)", x["src"])
    if m and x.get("rev"):
        out += f'（<a href="https://{m.group(1)}.wikipedia.org/w/index.php?title={m.group(2)}&amp;oldid={x["rev"]}" rel="noopener">確かめた版</a>）'
    out += "</p>"
    if x.get("quote"):
        out += f'\n<blockquote class="quote" cite="{esc(x["src"])}">出典の原文：「{esc(x["quote"])}」</blockquote>'
    return out


def element_tiles(formula, elements):
    out = []
    for sym, n in parse(formula).items():
        e = elements[sym]
        out.append(f'<div class="el"><small>{e["number"]}</small><b>{esc(sym)}</b><span>{esc(e["ja"])}</span><em>×{n}</em></div>')
    return "".join(out)


def reaction_card(r, me, by_id):
    other = r["pair"][1] if r["pair"][0] == me["id"] else r["pair"][0]
    om = by_id[other]
    who = "同じ分子どうし" if other == me["id"] else f'<a href="../{esc(om["id"])}/">{esc(om["ja"])}</a>（{fml(om["formula"])}）と'
    needs = f'（{esc(by_id[r["needs"]]["ja"])}も必要です）' if r.get("needs") else ""
    return f"""<li class="rx">
<h3>{who}：{esc(r["ja"])} <span class="kind">{esc(r["kind"])}</span></h3>
<p class="eq">{side(r["lhs"])} → {side(r["rhs"])}</p>
<p>{esc(r["note"])}{needs}</p>
{source_html(r)}
</li>"""


def cat_link(m):
    c = m.get("cat")
    return f'｜<a href="../../zukan/?c={c}">{esc(CAT_LABEL[c])}</a>' if c else ""


def molecule_page(m, *, prev, nxt, elements, reactions, by_id, ty=None):
    """ty: この分子を分身にするタイプ（16種の分子だけ）。友だちに送ったときのカードと、さそい文に使う。"""
    friend = f'友だちは「{esc(ty["name"])}」、分身は「{esc(ty["nick"])}」でした。' if ty else f'友だちの分身は、この「{esc(m["ja"])}」でした。'
    f = fml_text(m["formula"])
    rx = [r for r in reactions if m["id"] in r["pair"]]
    if rx:
        rx_html = f'<ul class="rxs">{"".join(reaction_card(r, m, by_id) for r in rx)}</ul>'
    elif m.get("noble"):
        rx_html = f'<p class="fact">{esc(m["ja"])}は貴ガスの仲間で、ほとんど反応しません。</p><p class="src">出典：<a href="{INERT_SRC}" rel="noopener">{esc(src_text(INERT_SRC))}</a></p>'
    else:
        rx_html = f'<p class="fact">このサイトに登録した反応の中には、{esc(m["ja"])}が出てくるものはありません。</p>'
    body = f"""<nav class="crumbs" aria-label="現在地"><a href="../../">ぶんしんだん</a> › <a href="../../zukan/">分子図鑑</a> › {esc(m["ja"])}</nav>
<p class="invite" id="invite" hidden>{friend}あなたも診断すると、2人の{"相性" if ty else "分子を混ぜたときの反応"}がわかります。</p>
<article class="card res">
<h1><span class="formula">{fml(m["formula"])}</span><span class="mname">{esc(m["ja"])}</span></h1>
<p class="en"><span lang="en">{esc(m["en"])}</span>{cat_link(m)}</p>
<figure class="struct"><img src="../../img/mol/{esc(m["id"])}.svg" width="360" height="240" alt="{esc(m["ja"])}の構造の絵"><figcaption>原子のつながり方（PubChem の構造データをもとに描いた図）</figcaption></figure>
<div class="elems">{element_tiles(m["formula"], elements)}</div>
<p class="fact">{esc(m["fact"])}</p>
{source_html(m)}
<p class="src">化学式の照合先：<a href="https://pubchem.ncbi.nlm.nih.gov/compound/{m["cid"]}" rel="noopener">PubChem CID {m["cid"]}</a></p>
</article>
<div class="acts">
<a class="p" href="../../?a={esc(m["id"])}">診断して、{"友だちとの相性を見る" if ty else esc(m["ja"]) + "と反応させる"}</a>
<a href="../../">ふつうに診断する（16問・約2分）</a>
</div>
<section class="card" aria-labelledby="rxh">
<h2 class="qn" id="rxh">{esc(m["ja"])}の反応（{len(rx)}件）</h2>
{rx_html}
<p class="note">このサイトに登録した、出典のある反応だけを出しています。</p>
</section>
<nav class="pager" aria-label="となりの分子">
<a rel="prev" href="../{esc(prev["id"])}/">← {esc(prev["ja"])}</a>
<a href="../../zukan/">分子図鑑へ</a>
<a rel="next" href="../{esc(nxt["id"])}/">{esc(nxt["ja"])} →</a>
</nav>
<script>if(/[?&]from=share/.test(location.search))document.getElementById("invite").hidden=false</script>"""
    return layout(
        title=f'{ty["name"]}の分身は「{ty["nick"]}」｜{SITE_NAME}' if ty else f'{m["ja"]}（{f}）｜{SITE_NAME}',
        description=f'{ty["line"]}16問であなたのタイプと分身がわかる診断。分身の正体は{m["ja"]}（{f}）。' if ty else f'{m["ja"]}（{f}）：{m["fact"]} 16問の化学式診断「ぶんしんだん」の分子のひとつ。あなたの分身はどの分子？',
        path=f'm/{m["id"]}/', depth=2, body=body, og_image=f'og/{m["id"]}.png',
    )


def zukan_page(mols, reactions):
    n_rx = {m["id"]: sum(1 for r in reactions if m["id"] in r["pair"]) for m in mols}
    items = []
    for m in mols:
        atoms = " ".join(parse(m["formula"]))
        key = " ".join([m["ja"], m["en"], m["formula"], m["id"]]).lower()
        items.append(
            f'<li data-k="{esc(key)}" data-e="{esc(atoms)}" data-c="{esc(m.get("cat", ""))}"><a href="../m/{esc(m["id"])}/">'
            f'<img src="../img/mol/{esc(m["id"])}.svg" width="120" height="80" alt="" loading="lazy">'
            f'<b>{fml(m["formula"])}</b><span>{esc(m["ja"])}</span><small>反応 {n_rx[m["id"]]}件</small></a></li>'
        )
    used = [(k, label, sum(1 for m in mols if m.get("cat") == k)) for k, label in CATEGORIES]
    chips = ""
    if any(n for _k, _l, n in used):
        chips = ('<div class="chips" role="group" aria-label="種類でしぼる"><button type="button" class="chip" data-c="" aria-pressed="true">ぜんぶ</button>'
                 + "".join(f'<button type="button" class="chip" data-c="{k}" aria-pressed="false">{esc(label)} <small>{n}</small></button>' for k, label, n in used if n)
                 + '</div>\n<p class="note">種類は、身近な場面でのくくりです（化学の正式な分類ではありません）。</p>\n')
    body = f"""<nav class="crumbs" aria-label="現在地"><a href="../">ぶんしんだん</a> › 分子図鑑</nav>
<h1 class="ptitle">分子図鑑 <small>{len(mols)}種</small></h1>
<p class="lead">診断に出てくる分子の一覧です。どれも実在する分子で、出典と PubChem の番号つき。</p>
<form class="search" role="search" onsubmit="return false">
<label for="q">名前・化学式・元素記号でさがす</label>
<input type="search" id="q" autocomplete="off" placeholder="れい：水、CO2、caffeine、Na">
</form>
{chips}<p class="note" id="count" aria-live="polite">{len(mols)}種を表示しています。</p>
<ul class="grid" id="grid">
{chr(10).join(items)}
</ul>
<p class="note" id="none" hidden>見つかりませんでした。ひらがなではなく、分子の名前（漢字・カタカナ）、英語名、化学式でためしてください。</p>
<script src="../js/zukan.js"></script>"""
    return layout(
        title=f"分子図鑑（{len(mols)}種）｜{SITE_NAME}",
        description=f"化学式診断「ぶんしんだん」に出てくる分子{len(mols)}種の一覧。名前・化学式・元素でさがせます。どれも実在する分子で、出典つき。",
        path="zukan/", depth=1, body=body, og_image="og/site.png", og_type="website",
    )


def sitemap(mols):
    urls = [SITE_URL, SITE_URL + "zukan/"] + [f'{SITE_URL}m/{m["id"]}/' for m in mols]
    rows = "\n".join(f"<url><loc>{esc(u)}</loc></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}\n</urlset>\n'


def outputs():
    """作るファイルの {パス: 中身}。"""
    mols, reactions = load("molecules.json"), load("reactions.json")
    elements = {e["symbol"]: e for e in load("elements.json")}
    by_id = {m["id"]: m for m in mols}
    types = {t["mol"]: t for t in load("types.json")["types"]}
    out = {}
    for i, m in enumerate(mols):
        out[f'm/{m["id"]}/index.html'] = molecule_page(
            m, prev=mols[i - 1], nxt=mols[(i + 1) % len(mols)], elements=elements, reactions=reactions, by_id=by_id, ty=types.get(m["id"]))
    out["zukan/index.html"] = zukan_page(mols, reactions)
    out["sitemap.xml"] = sitemap(mols)
    out["robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n"
    out["sw.js"] = service_worker(out, mols)
    return out


# オフラインで使うために保存する、手で書いたファイル（作るページと構造の絵は service_worker() が足す）
STATIC_ASSETS = [
    "index.html", "css/style.css", "logic.js", "js/app.js", "js/compat.js", "js/zukan.js",
    "data/molecules.json", "data/reactions.json", "data/elements.json", "data/questions.json", "data/types.json",
    "manifest.webmanifest", "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
    "fonts/mplus-rounded-500.woff2", "fonts/mplus-rounded-800.woff2", "fonts/mplus-rounded-900.woff2",
    "img/hakase/hakase-smile.webp", "img/hakase/hakase-hmm.webp", "img/hakase/hakase-laugh.webp", "img/hakase/flask.webp",
]


def service_worker(pages, mols):
    """保存するファイルの一覧と、その中身ぜんぶから決まる版の名前を入れた sw.js。"""
    digest = hashlib.sha256()
    assets = ["./"]
    for path in STATIC_ASSETS + [f'img/mol/{m["id"]}.svg' for m in mols]:
        digest.update(path.encode() + b"\0" + (ROOT / path).read_bytes())
        if path != "index.html":
            assets.append(path)
    for path, text in sorted(pages.items()):
        if path.endswith("index.html"):
            digest.update(path.encode() + b"\0" + text.encode("utf-8"))
            assets.append(path[: -len("index.html")])
    template = (ROOT / "scripts" / "sw.template.js").read_text(encoding="utf-8")
    digest.update(template.encode("utf-8"))
    return (template.replace("__VERSION__", "bunshindan-" + digest.hexdigest()[:12])
            .replace("__ASSETS__", json.dumps(assets, ensure_ascii=False, indent=0).replace("\n", "")))


def main():
    out = outputs()
    shutil.rmtree(ROOT / "m", ignore_errors=True)   # なくなった分子のページを残さない
    for path, text in out.items():
        p = ROOT / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(f"{len(out)} 個のファイルを作りました（分子ページ {sum(1 for k in out if k.startswith('m/'))}）")


if __name__ == "__main__":
    main()
