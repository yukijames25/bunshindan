"""サイトで使う文字だけを入れたフォント（woff2）を作る。開発する人だけが使う道具。

フォント: M PLUS Rounded 1c（SIL Open Font License 1.1。fonts/OFL.txt）
どうでもいい研究所と同じフォント。日本語フォントは1つ3MB以上あるので、サイトに出てくる文字だけに絞る。
分子や反応を足したら動かしなおす（tests/test_build.py が、フォントにない文字を教えてくれる）。

使い方:  pip install fonttools brotli
         python scripts/make_font.py
"""
import json
import pathlib
import urllib.request

from fontTools import subset

ROOT = pathlib.Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "fonts"
OUT = ROOT / "fonts"
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/mplusrounded1c/"
WEIGHTS = {"500": "MPLUSRounded1c-Medium.ttf", "800": "MPLUSRounded1c-ExtraBold.ttf", "900": "MPLUSRounded1c-Black.ttf"}
# いちばん太い 900 はロゴだけに使うので、その文字だけ入れる
DISPLAY_TEXT = "ぶんしんだん"
# 英語の原文・URL・構造式は、丸ゴシックの英字（ASCII）で足りるので、文字集めから外す
SKIP_KEYS = {"src", "quote", "smiles", "en"}


def collect_chars():
    chars = set()

    def walk(x):
        if isinstance(x, str):
            chars.update(x)
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in SKIP_KEYS:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for f in sorted((ROOT / "data").glob("*.json")):
        walk(json.loads(f.read_text("utf-8")))
    # 画面とページの組み立てに出てくる文字
    for f in [ROOT / "index.html", *(ROOT / "js").glob("*.js"), ROOT / "scripts" / "build.py"]:
        chars.update(f.read_text("utf-8"))
    # いつでも使う文字：ASCII・ひらがな・カタカナ・よく使う記号
    chars.update(chr(c) for c in range(0x20, 0x7F))
    chars.update(chr(c) for c in range(0x3040, 0x30FF + 1))
    chars.update("、。・「」『』（）！？〜ー…―‐→←↑↓⇄⇔×÷±％＃＆＋－＝：；／＠￥〇々〆ヶ　０１２３４５６７８９")
    return "".join(sorted(c for c in chars if c >= " " and not ("\ud800" <= c <= "\udfff")))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    text = collect_chars()
    for weight, name in WEIGHTS.items():
        src = CACHE / name
        if not src.exists():
            print(f"ダウンロード: {name}")
            urllib.request.urlretrieve(BASE + name, src)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["*"]
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        font = subset.load_font(str(src), opts)
        cmap = font.getBestCmap()
        want = DISPLAY_TEXT if weight == "900" else text
        sub = subset.Subsetter(opts)
        sub.populate(text=want)
        sub.subset(font)
        out = OUT / f"mplus-rounded-{weight}.woff2"
        missing = [c for c in want if ord(c) > 0x20 and ord(c) not in cmap]
        if missing:
            print(f"  ※ フォントにない文字（ほかのフォントで表示されます）: {''.join(missing)}")
        subset.save_font(font, str(out), opts)
        print(f"{out.relative_to(ROOT)}: {out.stat().st_size // 1024}KB")
    # どの文字が入っているかを書いておく（テストが足りない文字を調べるのに使う）
    (OUT / "charset.txt").write_text(text, "utf-8")
    print(f"文字数: {len(text)}")


if __name__ == "__main__":
    main()
