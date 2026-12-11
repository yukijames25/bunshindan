"""出典ページを開いて、データに書いた原文（quote）が本当にそのページにあるかを確かめる。

分子（豆知識）と反応には、出典の URL（src）と、根拠になる原文の一部（quote）を持たせている。
ウィキペディアは書きかわるので、確かめた版の番号（rev）も持ち、その版のページで照らし合わせる。

使い方:
  python scripts/check_sources.py                 全部確かめる（1つでも原文が見つからなければ終了コード1）
  python scripts/check_sources.py --url URL --quote "原文"   1件だけ試す（ウィキペディアなら、いまの版の番号も出す）
（ライブラリ不要。インターネット接続が必要）
"""
import html
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
WIKI = re.compile(r"^https://([a-z]+)\.wikipedia\.org/wiki/([^#?]+)")
_cache = {}


def fetch(url):
    if url in _cache:
        return _cache[url]
    last = None
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bunshindan-verify (source check)"})
            with urllib.request.urlopen(req, timeout=40) as res:
                _cache[url] = res.read().decode("utf-8", errors="replace")
                time.sleep(1.0)  # ウィキペディアに負担をかけないよう、1秒あける
                return _cache[url]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 + 10 * attempt)  # 429（混みあい）のときは長めに待つ
    raise RuntimeError(f"{url}: {last}")


def page_text(raw):
    """HTML から、目に見える文章だけを取り出す（脚注の番号 [1] などは除く）。"""
    raw = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", raw)
    raw = re.sub(r'(?is)<sup[^>]*class="[^"]*(reference|noprint)[^"]*"[^>]*>.*?</sup>', "", raw)
    raw = re.sub(r"(?s)<[^>]+>", "", raw)
    return norm(html.unescape(raw))


def norm(s):
    s = s.replace(" ", " ").replace("​", "").replace("⁠", "")
    s = re.sub(r"\[\d+\]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def squeeze(s):
    """空白をぜんぶ取る（化学式の「H 2 O」のような、タグの切れ目の空白の違いを気にしないため）。"""
    return re.sub(r"\s+", "", norm(s))


def wiki_url(src, rev=None):
    m = WIKI.match(src)
    if not m:
        return None
    lang, title = m.groups()
    url = f"https://{lang}.wikipedia.org/w/index.php?title={title}"
    return url + (f"&oldid={rev}" if rev else "")


def current_rev(src):
    m = WIKI.match(src)
    lang, title = m.groups()
    api = f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=ids&format=json&redirects=1&titles={title}"
    pages = json.loads(fetch(api))["query"]["pages"]
    return next(iter(pages.values()))["revisions"][0]["revid"]


def check(src, quote, rev=None):
    """原文がページにあれば True。"""
    text = page_text(fetch(wiki_url(src, rev) or src))
    return squeeze(quote) in squeeze(text)


def items():
    for name, kind in (("molecules.json", "分子"), ("reactions.json", "反応")):
        for x in json.loads((ROOT / "data" / name).read_text(encoding="utf-8")):
            yield kind, x


def main():
    args = sys.argv[1:]
    if "--url" in args:
        src, quote = args[args.index("--url") + 1], args[args.index("--quote") + 1]
        rev = current_rev(src) if WIKI.match(src) else None
        ok = check(src, quote, rev)
        print(("OK  原文がありました" if ok else "NG  原文が見つかりません") + (f"  rev={rev}" if rev else ""))
        sys.exit(0 if ok else 1)

    bad, n, missing = [], 0, []
    for kind, x in items():
        if not x.get("quote"):
            missing.append(f"{kind} {x['id']}")
            continue
        n += 1
        try:
            ok = check(x["src"], x["quote"], x.get("rev"))
        except Exception as e:  # noqa: BLE001
            bad.append(f"{kind} {x['id']}: ページを開けません ({e})")
            continue
        if ok:
            print(f"OK  {kind} {x['id']}")
        else:
            bad.append(f"{kind} {x['id']}: 原文が見つかりません: {x['quote']!r} （{x['src']} rev={x.get('rev')}）")
    if missing:
        print(f"\n原文（quote）がまだないもの {len(missing)} 件:", *missing, sep="\n- ")
    if bad:
        print("\n確かめられなかったもの:", *bad, sep="\n- ")
        sys.exit(1)
    if missing and "--allow-missing" not in args:
        sys.exit(1)
    print(f"\n{n} 件の原文を、出典ページで確かめました。")


if __name__ == "__main__":
    main()
