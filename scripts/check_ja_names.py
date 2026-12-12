"""分子の日本語名（ja）が、日本語版ウィキペディアの記事名と合っているかを確かめる。

出典（src）の英語版の記事から、日本語版へのリンク（言語間リンク）をたどって記事名を取り、
データの ja とくらべる。ja が記事名そのもの、または「記事名（よく使う呼び名）」の形なら一致とする
（例：「アセチルサリチル酸（アスピリン）」）。

出典が分子そのものの記事でないもの（「水の性質」など）や、日本語版に記事がないものは、
下の KNOWN に理由を書いて、一致の扱いにしている。

使い方: python scripts/check_ja_names.py   （要インターネット。ずれがあれば終了コード1）
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://en.wikipedia.org/w/api.php"

# id: (日本語版の記事名または状況, ずれてよい理由)
KNOWN = {
    "h2o": ("水の性質", "出典が「水の性質」の記事。分子の記事は「水」"),
    "hcl": ("塩酸", "出典が塩酸（水溶液）の記事。HCl そのものの記事は「塩化水素」"),
    "bcarotene": ("Β-カロテン", "記事名の先頭が大文字のベータになっているだけ（β-カロテン）"),
    "pinene": (None, "日本語版は「ピネン」の記事の中の「α-ピネン」の節（α-ピネンはそこへの転送）"),
    "heme": (None, "出典はヘムB の記事。日本語版の記事は「ヘム」"),
    "chlorophyll": ("クロロフィル", "化学式はクロロフィルa（C55H72MgN4O5）。日本語版は「クロロフィル」の記事でまとめて説明している"),
    "retinol": (None, "日本語版の「レチノール」は「ビタミンA」への転送"),
}


def get(url):
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bunshindan-verify (name check)"})
            with urllib.request.urlopen(req, timeout=40) as res:
                return json.load(res)
        except Exception:  # noqa: BLE001
            time.sleep(min(90, 15 + 15 * attempt))   # 429（混みあい）のときは長めに待つ
    raise RuntimeError(url)


def ja_titles(en_titles):
    """英語版の記事名 → 日本語版の記事名（なければ None）"""
    out = {}
    for i in range(0, len(en_titles), 20):
        chunk = en_titles[i:i + 20]
        q = urllib.parse.quote("|".join(chunk))
        d = get(f"{API}?action=query&prop=langlinks&lllang=ja&lllimit=500&redirects=1&format=json&titles={q}")["query"]
        norm = {n["from"]: n["to"] for n in d.get("normalized", [])}
        red = {n["from"]: n["to"] for n in d.get("redirects", [])}
        pages = {p["title"]: p for p in d["pages"].values()}
        for t in chunk:
            t2 = norm.get(t, t)
            links = pages.get(red.get(t2, t2), {}).get("langlinks") or [{}]
            out[t] = links[0].get("*")
        time.sleep(5)
    return out


def matches(ours, title):
    return title is not None and (ours == title or re.sub(r"（.*）$", "", ours) == title)


def main():
    mols = json.loads((ROOT / "data" / "molecules.json").read_text(encoding="utf-8"))
    src = {}
    for m in mols:
        lang, t = re.match(r"https://(\w+)\.wikipedia\.org/wiki/(.+)", m["src"]).groups()
        src[m["id"]] = (lang, urllib.parse.unquote(t).replace("_", " "))
    titles = ja_titles(sorted({t for lang, t in src.values() if lang == "en"}))
    bad = []
    for m in mols:
        lang, t = src[m["id"]]
        ja = t if lang == "ja" else titles[t]
        if matches(m["ja"], ja):
            print(f"OK  {m['id']:16} {m['ja']}")
        elif m["id"] in KNOWN and KNOWN[m["id"]][0] == ja:
            print(f"OK  {m['id']:16} {m['ja']}  （{KNOWN[m['id']][1]}）")
        else:
            bad.append(f"{m['id']}: データ「{m['ja']}」 / 日本語版の記事名「{ja}」")
    if bad:
        print("\n記事名とずれているもの:", *bad, sep="\n- ")
        sys.exit(1)
    print(f"\n{len(mols)} 分子の日本語名を、日本語版ウィキペディアの記事名と確かめました。")


if __name__ == "__main__":
    main()
