"""PubChem から、各分子の CID と構造（SMILES）を取ってきて data/molecules.json に書く。

- cid: PubChem の化合物番号。英語名で引いた先頭の1件。
- smiles: PubChem の SMILES（原子のつながり方を1行で書いたもの）。構造の絵（img/mol/）のもとになる。

値は PubChem のものをそのまま入れる（手で書かない）。あとで scripts/verify_pubchem.py が、
データの cid・smiles・化学式が PubChem と同じかを確かめる。

使い方: python scripts/fetch_pubchem.py   （要インターネット。すでに cid と smiles がある分子は飛ばす。
          cid だけ書いてある分子は、その番号の SMILES を取る。--all で全部取り直す）
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"


def get(url):
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bunshindan-verify"})
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1 + 2 * attempt)
    raise RuntimeError(f"{url}: {last}")


def lookup(name):
    q = urllib.parse.quote(name)
    p = get(f"{API}/compound/name/{q}/property/MolecularFormula,SMILES,Title/JSON")["PropertyTable"]["Properties"][0]
    return p["CID"], p["SMILES"]


def dump(mols):
    text = ",\n".join(" " + json.dumps(m, ensure_ascii=False) for m in mols)
    (ROOT / "data" / "molecules.json").write_text("[\n" + text + "\n]\n", encoding="utf-8")


def main():
    path = ROOT / "data" / "molecules.json"
    mols = json.loads(path.read_text(encoding="utf-8"))
    redo = "--all" in sys.argv
    for m in mols:
        if not redo and "cid" in m and "smiles" in m:
            continue
        if "cid" in m and not redo:
            # CID を手で決めてある分子（同じ名前に番号がいくつもあるもの）は、その番号の SMILES を取る
            m["smiles"] = get(f"{API}/compound/cid/{m['cid']}/property/SMILES/JSON")["PropertyTable"]["Properties"][0]["SMILES"]
        else:
            m["cid"], m["smiles"] = lookup(m["en"])
        print(f"{m['id']:14} CID {m['cid']:<9} {m['smiles']}")
        time.sleep(0.25)
    dump(mols)


if __name__ == "__main__":
    main()
