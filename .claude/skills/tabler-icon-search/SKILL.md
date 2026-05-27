---
name: tabler-icon-search
description: >
  Tabler Icon Library（6,146 SVGs: filled / outline）をBGE-M3セマンティック検索
  + BM25 ハイブリッドで高精度に検索するスキル。
  「アイコンを探して」「SVGを検索して」「ログインアイコン」「矢印アイコン」「警告マーク」
  「icon for X」「find an icon」「アイコン候補を出して」などのキーワードで起動する。
  PowerPoint スキルと組み合わせてアイコン入りスライドを自動生成する用途にも使う。
  ユーザーが SVG/PNG ファイルそのものを要求した場合も本スキルを使う。
license: MIT
---

# Tabler Icon Search スキル

Tabler Icon Library（MIT ライセンス、6,146 アイコン）を自然言語クエリで検索し、
SVG/PNG ファイルパスを返すスキルです。

## 使い方

### エージェント向け CLI

```powershell
# 基本検索（デフォルト top 10、filled + outline 両方）
uv run python .github/skills/tabler-icon-search/scripts/search.py "ログイン"

# 件数・バリアント指定
uv run python .github/skills/tabler-icon-search/scripts/search.py "arrow down" --top-n 5 --variant outline

# 英語クエリも可
uv run python .github/skills/tabler-icon-search/scripts/search.py "warning triangle" --top-n 3

# BM25 重みを調整（0.0=セマンティックのみ、1.0=BM25のみ）
uv run python .github/skills/tabler-icon-search/scripts/search.py "user profile" --bm25-weight 0.3
```

出力は JSON 配列：

```json
[
  {
    "name": "login",
    "file_path": "icons/outline/login.svg",
    "variant": "outline",
    "score": 0.012245,
    "primary_ja": ["ログイン", "サインイン", "入室"]
  },
  ...
]
```

`file_path` はリポジトリルートからの相対パスです。絶対パスが必要な場合は `ROOT / file_path` で解決してください。

### Python API

```python
import sys
sys.path.insert(0, str(ROOT / ".github/skills/tabler-icon-search/scripts"))
from search import search_icons

results = search_icons("ログイン", top_n=5, variant="outline")
for r in results:
    print(r["name"], r["file_path"])
```

## ワークフロー

1. **クエリ受け取り** — ユーザーの意図を日本語・英語のクエリに変換  
2. **CLI 実行** — `scripts/search.py` を実行して上位候補を取得  
3. **結果提示** — アイコン名・バリアント・日本語ラベル一覧をユーザーに見せる  
4. **選択確認** — ユーザーが選んだアイコンの `file_path` を次の処理（コピー・挿入等）へ渡す  

## PowerPoint スキルとの連携

```
1. search_icons("矢印 右向き", top_n=3) → file_path を取得
2. SVG → PNG 変換（必要に応じて）
3. pptx スキルでスライドへ挿入
```

## データ構造

| ファイル | 内容 |
|---------|------|
| `src/icons.jsonl` | 6,146 件のアイコンメタデータ（name, file_path, semantics, search） |
| `src/icons_embeddings.npz` | BGE-M3 埋め込みベクトル（shape: 6146×1024, float32, L2正規化済み） |
| `icons/filled/` | 1,053 SVG（塗りつぶしスタイル） |
| `icons/outline/` | 5,093 SVG（アウトラインスタイル） |

## アイコン名の表記

- ケバブケース: `arrow-down`, `user-circle`, `brand-github`
- バリアント: `filled` = 塗りつぶし, `outline` = 線画（デフォルト推奨）

## 依存ライブラリ

```
sentence-transformers  # BGE-M3 モデル
rank-bm25              # BM25 インデックス
numpy                  # 埋め込み演算
```

いずれも `pyproject.toml` に記載済み。`uv sync` で一括インストール可能。

## Gradio UI

インタラクティブなブラウザUIを使う場合：

```powershell
uv run python src/svg_viewer.py
# → http://127.0.0.1:7860 が開く
```

各アイコンの **SVG** / **PNG** ボタンで直接ダウンロードできます。
