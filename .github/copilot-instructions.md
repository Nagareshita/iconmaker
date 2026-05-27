# GitHub Copilot エージェント指示

このリポジトリで GitHub Copilot (エージェントモード) を使用する際のルールと規約です。

---

## Python 実行環境: uv（必須）

**Pythonスクリプトの実行は必ず `uv` 環境で行うこと。** システムの Python や仮想環境を直接使ってはならない。

### プロジェクトセットアップ

```powershell
# uv のインストール（未インストールの場合）
winget install --id=astral-sh.uv -e

# Python 3.13 環境の作成
uv python install 3.13
uv venv --python 3.13 .venv

# 依存関係のインストール
uv sync          # pyproject.toml がある場合
uv pip install -r requirements.txt  # requirements.txt がある場合
```

### スクリプト実行ルール

```powershell
# ✅ 正しい方法: uv run を使う
uv run python script.py
uv run python -m scripts.run_eval

# ✅ 依存パッケージ付きで実行
uv run --with pandas --with numpy python script.py

# ❌ 禁止: システムPython や直接実行
python script.py
py script.py
.venv\Scripts\python.exe script.py
```

### インラインスクリプト（依存関係なし）

```python
# /// script
# requires-python = ">=3.13"
# dependencies = ["httpx", "rich"]
# ///
import httpx
```

```powershell
uv run script_with_inline_deps.py
```

### uv の主要コマンド

| 操作 | コマンド |
|------|---------|
| パッケージ追加 | `uv add <package>` |
| パッケージ削除 | `uv remove <package>` |
| 依存関係同期 | `uv sync` |
| ロック更新 | `uv lock` |
| スクリプト実行 | `uv run <script>` |
| Python バージョン確認 | `uv python list` |

---

## Agent Skills: 公式仕様に従ったフォルダ/ファイル構成

GitHub Copilot Agent Skills は **[Agent Skills オープン標準](https://github.com/github/awesome-copilot)** に準拠すること。

### 必須フォルダ構成

```
.github/skills/              ← GitHub Copilot の優先検出パス
└── <skill-name>/            ← スキル名: 小文字+ハイフン
    ├── SKILL.md             ← 必須: スキル定義（フロントマター + 指示）
    ├── scripts/             ← オプション: 実行可能スクリプト
    ├── references/          ← オプション: 参照ドキュメント
    ├── assets/              ← オプション: テンプレート・アイコン等
    └── evals/               ← オプション: テストケース
        └── evals.json
```

**補足パス（どちらも有効）:**
- `.agents/skills/<skill-name>/` ← Claude Code / 汎用エージェント向け
- `.claude/skills/<skill-name>/` ← Claude Code 向け

GitHub Copilot は `.github/skills/` を最優先で検出する。両方に置く場合は `.github/skills/` をマスターとして `.agents/skills/` はシンボリックリンクまたはコピーで管理する。

### SKILL.md の必須フォーマット

```markdown
---
name: skill-name-lowercase-hyphens   # 必須: ディレクトリ名と一致させる
description: >                         # 必須: いつ・何をするかを明確に記述
  このスキルが何をするか、どんな状況でCopilotが使うべきかを説明する。
  トリガーになる具体的なキーワードや文脈も含める。
license: MIT                           # オプション
---

# スキルのタイトル

スキルの本体（Markdown形式の指示）
```

### ネーミング規則

| 項目 | 規則 | 例 |
|------|------|-----|
| ディレクトリ名 | 小文字 + ハイフン | `pdf-processor` |
| `name` フィールド | ディレクトリ名と完全一致 | `pdf-processor` |
| スクリプト | snake_case.py | `extract_fields.py` |
| 参照ドキュメント | UPPER_CASE.md または lowercase.md | `REFERENCE.md` |

### Progressive Disclosure（段階的開示）の原則

スキルは3層構造で設計する：

1. **メタデータ層** (`name` + `description`) — 常にコンテキストに存在（~100語）
2. **SKILL.md 本文** — スキル起動時にロード（500行以下を目標）
3. **バンドルリソース** — 必要時にロード（`scripts/`, `references/`, `assets/`）

SKILL.md が500行を超える場合は、詳細を `references/` に移動してポインタを残す。

---

## GitHub Copilot エージェントの制約事項

GitHub Copilot エージェントは Claude Code と異なる点がある。スキルを書く際は考慮すること：

| 機能 | GitHub Copilot | Claude Code |
|------|---------------|-------------|
| サブエージェント | ❌ 非対応 | ✅ 対応 |
| Hooks システム | ❌ 非対応 | ✅ 対応 |
| ブラウザ起動 | ❌ 非対応 | ✅ 対応（環境依存） |
| SKILL.md 形式 | ✅ 同じ | ✅ 同じ |
| スクリプト実行 | ✅ 対応 | ✅ 対応 |

**Copilot 向けスキルを書く場合:**
- サブエージェントのスポーン処理は含めない
- テストケースは順次実行（並列不可）
- ブラウザ起動の代わりにファイル出力を使う
- `uv run` でスクリプトを実行するよう明示する

---

## コーディング規約

- Python: 3.13 以上を使用、型ヒントを付ける
- パッケージ管理: `uv` のみ（pip 直接実行は禁止）
- スクリプト内でパッケージをインストールする場合も `uv add` または `uv run --with` を使う
- ファイルパス: Windows 環境では `pathlib.Path` を使い、スラッシュの混在を避ける
- エンコーディング: UTF-8 を明示する（`open(f, encoding='utf-8')`）

---

## スキル作成チェックリスト

新しいスキルを作成する際は以下を確認すること：

- [ ] `.github/skills/<skill-name>/SKILL.md` が存在する
- [ ] SKILL.md の `name` フィールドがディレクトリ名と一致している
- [ ] `description` にトリガー条件が明確に書かれている
- [ ] スクリプトは `scripts/` フォルダに配置されている
- [ ] スクリプトは `uv run` で実行できるよう記述されている
- [ ] SKILL.md は500行以下（超える場合は `references/` を活用）
- [ ] GitHub Copilot の制約（サブエージェント不可等）を考慮している
