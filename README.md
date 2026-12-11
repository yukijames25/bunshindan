# ぶんしんだん

8問に答えると、実在する分子からあなたの「分身」を1つ選ぶ化学式診断。友だちにリンクを送ると、2人の分子を混ぜたときの反応が出ます。

## 要件
- 元素は周期表にあるものだけ。架空の分子・反応は出さない。
- 分子と反応は、すべて出典URLつきでデータに持つ。登録のない組み合わせは「記録された反応はありません」と出す。
- 化学式と元素は PubChem と照合し、1つでも違えば止める。
- サーバーなし。回答はどこにも送らない。共有リンクに入るのは分子のIDだけ。
- 診断の性格タグは回答の傾向で、分子の性質とは結びつけない。

## 構成
| ファイル | 中身 |
|---|---|
| `index.html` | 画面（1枚） |
| `data/molecules.json` | 分子25種（化学式・豆知識・出典・診断用の4軸） |
| `data/reactions.json` | 反応12件（反応式・種類・出典） |
| `data/elements.json` | 使う元素8種（原子番号・名前） |
| `scripts/chem.py` | 化学式を原子数に分ける |
| `scripts/verify_pubchem.py` | PubChem との照合 |
| `tests/test_data.py` | 通信なしのテスト（元素の実在、反応式のつり合い、出典の有無など） |

## 確かめ方
```
python -m unittest discover -s tests -v   # 通信なし
python scripts/verify_pubchem.py          # PubChem と照合（要インターネット）
```
公開リポジトリでは、push のたびに GitHub Actions が同じ2つを実行します。

## 表示
GitHub Pages（ブランチのルート）で `index.html` を配信します。データは `fetch` で読むので、ファイルを直接開くのではなく Pages かローカルサーバー（`python -m http.server`）で見てください。
