"""PubChem と照合する。データの化学式・元素・CID・構造（SMILES）が1つでも違えば終了コード1で止まる。

使い方: python scripts/verify_pubchem.py
（ライブラリ不要。インターネット接続が必要）
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from chem import parse  # noqa: E402

API = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"


def get(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bunshindan-verify"})
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1 + attempt)
    raise RuntimeError(f"{url}: {last}")


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def compounds():
    seen = {}
    for m in load("molecules.json"):
        seen[m["en"]] = m["formula"]
    for r in load("reactions.json"):
        for side in ("lhs", "rhs"):
            for _c, f, n in r[side]:
                seen.setdefault(n, f)
    return seen


def main():
    errors = []

    table = get(f"{API}/periodictable/JSON")["Table"]
    cols = table["Columns"]["Column"]
    rows = {r["Cell"][cols.index("Symbol")]: r["Cell"] for r in table["Row"]}
    for e in load("elements.json"):
        row = rows.get(e["symbol"])
        if row is None:
            errors.append(f"元素 {e['symbol']} が周期表にありません")
            continue
        if int(row[cols.index("AtomicNumber")]) != e["number"] or row[cols.index("Name")] != e["en"]:
            errors.append(f"元素 {e['symbol']}: データ {e['number']} {e['en']} / PubChem {row[cols.index('AtomicNumber')]} {row[cols.index('Name')]}")
        else:
            print(f"OK  元素 {e['symbol']:2} {e['number']:>3} {e['en']}")

    # 分子に書いてある CID と SMILES が、PubChem のその番号のものと同じか（まとめて1回で聞く）
    mols = load("molecules.json")
    by_cid = {}
    for i in range(0, len(mols), 100):
        cids = ",".join(str(m["cid"]) for m in mols[i:i + 100])
        for p in get(f"{API}/compound/cid/{cids}/property/MolecularFormula,SMILES/JSON")["PropertyTable"]["Properties"]:
            by_cid[p["CID"]] = p
    name_cid = {m["en"]: m["cid"] for m in mols}
    for m in mols:
        p = by_cid.get(m["cid"])
        if p is None:
            errors.append(f"{m['id']}: CID {m['cid']} が PubChem にありません")
        elif p["SMILES"] != m["smiles"]:
            errors.append(f"{m['id']}: SMILES がデータ {m['smiles']} / PubChem {p['SMILES']}")
        elif parse(p["MolecularFormula"].replace("+", "").replace("-", "")) != parse(m["formula"]):
            errors.append(f"{m['id']}: CID {m['cid']} の化学式は {p['MolecularFormula']}（データ {m['formula']}）")

    for name, formula in compounds().items():
        q = urllib.parse.quote(name)
        try:
            props = get(f"{API}/compound/name/{q}/property/MolecularFormula,Title/JSON")["PropertyTable"]["Properties"][0]
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: PubChem で見つかりません ({e})")
            continue
        theirs = parse(props["MolecularFormula"].replace("+", "").replace("-", ""))
        if name in name_cid and name_cid[name] != props["CID"]:
            # 同じ名前に PubChem の番号がいくつもあるとき（例: heme）は、データの番号がその中にあればよい
            cids = get(f"{API}/compound/name/{q}/cids/JSON")["IdentifierList"]["CID"]
            if name_cid[name] not in cids:
                errors.append(f"{name}: データの CID {name_cid[name]} は、PubChem でこの名前を引いた結果 {cids} にありません")
                continue
            print(f"OK  {name:20} {formula:12} PubChem CID {name_cid[name]}（この名前の {len(cids)} 件のうちの1つ）")
            continue
        if theirs != parse(formula):
            errors.append(f"{name}: データ {formula} / PubChem {props['MolecularFormula']} (CID {props['CID']})")
        else:
            print(f"OK  {name:20} {formula:12} PubChem CID {props['CID']} {props['MolecularFormula']}")
        time.sleep(0.25)  # PubChem の利用目安（1秒5件まで）を守る

    if errors:
        print("\n不一致があります:", *errors, sep="\n- ")
        sys.exit(1)
    print("\nすべて PubChem と一致しました。")


if __name__ == "__main__":
    main()
