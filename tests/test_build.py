"""作ったページのテスト（通信なし）。

- scripts/build.py を動かし直しても、コミットしてあるページと同じになる（作り忘れがない）
- 分子ごとのページ・OGP 画像・構造の絵が、全分子ぶんある
- ページの中のリンクと画像が、どれも実在するファイルを指している（リンク切れがない）
- sitemap.xml に全ページが入っている
"""
import json
import pathlib
import re
import struct
import sys
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402

MOLECULES = json.loads((ROOT / "data" / "molecules.json").read_text(encoding="utf-8"))
REACTIONS = json.loads((ROOT / "data" / "reactions.json").read_text(encoding="utf-8"))
PAGES = ["index.html", "zukan/index.html"] + [f"m/{m['id']}/index.html" for m in MOLECULES]


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.meta, self.ids, self.imgs_without_alt, self.h1 = [], {}, [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "meta" and (a.get("property") or a.get("name")):
            self.meta[a.get("property") or a.get("name")] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.meta["canonical"] = a["href"]
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt.append(a.get("src"))
        for k in ("href", "src"):
            if a.get(k) and tag != "meta":
                self.links.append(a[k])


def collect(path):
    c = Collector()
    c.feed((ROOT / path).read_text(encoding="utf-8"))
    return c


def png_size(path):
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", head[16:24])


class BuildTest(unittest.TestCase):
    def test_committed_pages_are_up_to_date(self):
        stale = [p for p, text in build.outputs().items()
                 if not (ROOT / p).exists() or (ROOT / p).read_text(encoding="utf-8") != text]
        self.assertEqual(stale, [], "python scripts/build.py を動かしてコミットしてください")

    def test_no_leftover_molecule_pages(self):
        dirs = {p.name for p in (ROOT / "m").iterdir()}
        self.assertEqual(dirs, {m["id"] for m in MOLECULES})

    def test_every_molecule_has_images(self):
        for m in MOLECULES:
            svg = ROOT / "img" / "mol" / f"{m['id']}.svg"
            self.assertTrue(svg.exists(), f"{svg} がありません（python scripts/make_structures.py）")
            self.assertIn("<svg", svg.read_text(encoding="utf-8")[:200])
            og = ROOT / "og" / f"{m['id']}.png"
            self.assertTrue(og.exists(), f"{og} がありません（node scripts/make-images.mjs）")
            self.assertEqual(png_size(og), (1200, 630), og)
            self.assertLess(og.stat().st_size, 300_000, f"{og} が大きすぎます")
        self.assertEqual({p.stem for p in (ROOT / "og").glob("*.png")}, {m["id"] for m in MOLECULES} | {"site"})
        self.assertEqual({p.stem for p in (ROOT / "img" / "mol").glob("*.svg")}, {m["id"] for m in MOLECULES})

    def test_icons(self):
        self.assertEqual(png_size(ROOT / "icons" / "icon-192.png"), (192, 192))
        self.assertEqual(png_size(ROOT / "icons" / "icon-512.png"), (512, 512))
        self.assertEqual(png_size(ROOT / "icons" / "icon-maskable-512.png"), (512, 512))
        manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
        for icon in manifest["icons"]:
            self.assertTrue((ROOT / icon["src"]).exists(), icon)


class PageTest(unittest.TestCase):
    def test_head_tags(self):
        for path in PAGES:
            c = collect(path)
            url = build.SITE_URL + re.sub(r"index\.html$", "", path)
            self.assertEqual(c.meta.get("canonical"), url, path)
            self.assertEqual(c.meta.get("og:url"), url, path)
            self.assertEqual(c.meta.get("twitter:card"), "summary_large_image", path)
            self.assertGreaterEqual(len(c.meta.get("description", "")), 30, path)
            self.assertLessEqual(len(c.meta.get("description", "")), 160, path)
            self.assertTrue(c.meta.get("og:title"), path)
            self.assertTrue(c.meta.get("og:description"), path)
            img = c.meta.get("og:image", "")
            self.assertTrue(img.startswith(build.SITE_URL), path)
            self.assertTrue((ROOT / img[len(build.SITE_URL):]).exists(), f"{path}: {img}")
            self.assertEqual(c.h1, 1, f"{path}: h1 は1つ")
            self.assertEqual(len(c.ids), len(set(c.ids)), f"{path}: id が重複")
            self.assertEqual(c.imgs_without_alt, [], path)

    def test_molecule_og_image_is_its_own(self):
        for m in MOLECULES:
            c = collect(f"m/{m['id']}/index.html")
            self.assertEqual(c.meta["og:image"], f"{build.SITE_URL}og/{m['id']}.png")

    def test_no_broken_internal_links(self):
        broken = []
        for path in PAGES:
            base = (ROOT / path).parent
            for link in collect(path).links:
                if re.match(r"^(https?:|mailto:|#|data:)", link):
                    self.assertFalse(link.startswith("http:"), f"{path}: {link} は https にしてください")
                    continue
                target = (base / link.split("#")[0].split("?")[0]).resolve()
                if target.is_dir():
                    target = target / "index.html"
                if not target.exists() or ROOT not in target.parents:
                    broken.append(f"{path} → {link}")
        self.assertEqual(broken, [])

    def test_molecule_page_shows_data(self):
        for m in MOLECULES:
            text = (ROOT / "m" / m["id"] / "index.html").read_text(encoding="utf-8")
            self.assertIn(build.esc(m["fact"]), text, m["id"])
            self.assertIn(f'href="{build.esc(m["src"])}"', text, m["id"])
            self.assertIn(f"pubchem.ncbi.nlm.nih.gov/compound/{m['cid']}", text, m["id"])
            self.assertIn(f'href="../../?a={m["id"]}"', text, m["id"])
            for r in REACTIONS:
                if m["id"] in r["pair"]:
                    self.assertIn(f'href="{build.esc(r["src"])}"', text, f"{m['id']} / {r['id']}")

    def test_zukan_lists_every_molecule(self):
        text = (ROOT / "zukan" / "index.html").read_text(encoding="utf-8")
        for m in MOLECULES:
            self.assertIn(f'href="../m/{m["id"]}/"', text)

    def test_sitemap(self):
        text = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        locs = re.findall(r"<loc>(.*?)</loc>", text)
        want = [build.SITE_URL + re.sub(r"index\.html$", "", p) for p in PAGES]
        self.assertEqual(sorted(locs), sorted(want))
        self.assertIn(f"Sitemap: {build.SITE_URL}sitemap.xml", (ROOT / "robots.txt").read_text(encoding="utf-8"))

    def test_index_counts_match_data(self):
        # トップページに書いた問数が、データと同じ
        n = len(json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))["questions"])
        text = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn(f"{n}問", text)
        self.assertEqual(set(re.findall(r"(\d{2,})問", text)), {str(n)})  # 「1問前に戻る」などは数えない


if __name__ == "__main__":
    unittest.main()
