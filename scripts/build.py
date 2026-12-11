"""data/ から、検索エンジンや SNS にも中身が見える静的ページを作る。

作るもの（どれも data/ が同じなら毎回同じ内容になる）:
- m/<分子ID>/index.html   分子ごとのページ（結果の共有先。OGP つき）
- zukan/index.html         分子図鑑（一覧と検索）
- sitemap.xml / robots.txt

使い方: python scripts/build.py   （ライブラリ不要）
CI では、作り直しても差分が出ないこと（作り忘れがないこと）を確かめる。
"""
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
<meta name="theme-color" content="#0f8b8d">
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
<p class="brand"><a href="{up}">ぶんしん<span>だん</span></a></p>
<nav aria-label="サイト内"><a href="{up}">診断する</a><a href="{up}zukan/">分子図鑑</a></nav>
</header>
<main class="wrap" id="main">
{body}
</main>
<footer>
<p>分子と反応は、実在するものだけを出典つきで載せています。化学式は <a href="https://pubchem.ncbi.nlm.nih.gov/">PubChem</a> と照合しています。<br>診断の回答はどこにも送られません。</p>
</footer>
</body>
</html>
"""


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
<p class="src">出典：<a href="{esc(r["src"])}" rel="noopener">{esc(src_text(r["src"]))}</a></p>
</li>"""


def molecule_page(m, *, prev, nxt, elements, reactions, by_id):
    f = fml_text(m["formula"])
    rx = [r for r in reactions if m["id"] in r["pair"]]
    if rx:
        rx_html = f'<ul class="rxs">{"".join(reaction_card(r, m, by_id) for r in rx)}</ul>'
    elif m.get("noble"):
        rx_html = f'<p class="fact">{esc(m["ja"])}は貴ガスの仲間で、ほとんど反応しません。</p><p class="src">出典：<a href="{INERT_SRC}" rel="noopener">{esc(src_text(INERT_SRC))}</a></p>'
    else:
        rx_html = f'<p class="fact">このサイトに登録した反応の中には、{esc(m["ja"])}が出てくるものはありません。</p>'
    body = f"""<nav class="crumbs" aria-label="現在地"><a href="../../">ぶんしんだん</a> › <a href="../../zukan/">分子図鑑</a> › {esc(m["ja"])}</nav>
<p class="invite" id="invite" hidden>友だちの分身は、この「{esc(m["ja"])}」でした。あなたも診断すると、2人の分子を混ぜたときの反応がわかります。</p>
<article class="card res">
<h1><span class="formula">{fml(m["formula"])}</span><span class="mname">{esc(m["ja"])}</span></h1>
<p class="en" lang="en">{esc(m["en"])}</p>
<figure class="struct"><img src="../../img/mol/{esc(m["id"])}.svg" width="360" height="240" alt="{esc(m["ja"])}の構造の絵"><figcaption>原子のつながり方（PubChem の構造データをもとに描いた図）</figcaption></figure>
<div class="elems">{element_tiles(m["formula"], elements)}</div>
<p class="fact">{esc(m["fact"])}</p>
<p class="src">出典：<a href="{esc(m["src"])}" rel="noopener">{esc(src_text(m["src"]))}</a></p>
<p class="src">化学式の照合先：<a href="https://pubchem.ncbi.nlm.nih.gov/compound/{m["cid"]}" rel="noopener">PubChem CID {m["cid"]}</a></p>
</article>
<div class="acts">
<a class="p" href="../../?a={esc(m["id"])}">診断して、{esc(m["ja"])}と反応させる</a>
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
        title=f'{m["ja"]}（{f}）｜{SITE_NAME}',
        description=f'{m["ja"]}（{f}）：{m["fact"]} 16問の化学式診断「ぶんしんだん」の分子のひとつ。あなたの分身はどの分子？',
        path=f'm/{m["id"]}/', depth=2, body=body, og_image=f'og/{m["id"]}.png',
    )


def zukan_page(mols, reactions):
    n_rx = {m["id"]: sum(1 for r in reactions if m["id"] in r["pair"]) for m in mols}
    items = []
    for m in mols:
        atoms = " ".join(parse(m["formula"]))
        key = " ".join([m["ja"], m["en"], m["formula"], m["id"]]).lower()
        items.append(
            f'<li data-k="{esc(key)}" data-e="{esc(atoms)}"><a href="../m/{esc(m["id"])}/">'
            f'<img src="../img/mol/{esc(m["id"])}.svg" width="120" height="80" alt="" loading="lazy">'
            f'<b>{fml(m["formula"])}</b><span>{esc(m["ja"])}</span><small>反応 {n_rx[m["id"]]}件</small></a></li>'
        )
    body = f"""<nav class="crumbs" aria-label="現在地"><a href="../">ぶんしんだん</a> › 分子図鑑</nav>
<h1 class="ptitle">分子図鑑 <small>{len(mols)}種</small></h1>
<p class="lead">診断に出てくる分子の一覧です。どれも実在する分子で、出典と PubChem の番号つき。</p>
<form class="search" role="search" onsubmit="return false">
<label for="q">名前・化学式・元素記号でさがす</label>
<input type="search" id="q" autocomplete="off" placeholder="れい：水、CO2、caffeine、Na">
</form>
<p class="note" id="count" aria-live="polite">{len(mols)}種を表示しています。</p>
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
    out = {}
    for i, m in enumerate(mols):
        out[f'm/{m["id"]}/index.html'] = molecule_page(
            m, prev=mols[i - 1], nxt=mols[(i + 1) % len(mols)], elements=elements, reactions=reactions, by_id=by_id)
    out["zukan/index.html"] = zukan_page(mols, reactions)
    out["sitemap.xml"] = sitemap(mols)
    out["robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n"
    return out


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
