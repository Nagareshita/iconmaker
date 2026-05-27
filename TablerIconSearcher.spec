# TablerIconSearcher.spec
# PyInstaller ビルド定義
#
# ビルド方法:
#   uv add pyinstaller --dev
#   uv run pyinstaller TablerIconSearcher.spec
#
# 出力: dist/TablerIconSearcher/ フォルダ
#       → dist/TablerIconSearcher/TablerIconSearcher.exe をダブルクリックで起動
#
# 動作:
#   起動 → タスクトレイにアイコンが出現 → ブラウザが自動で開く
#   停止 → トレイアイコンを右クリック → 「終了」

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# ── パス ─────────────────────────────────────────────────────────────────────
ROOT = Path(SPECPATH)   # noqa: F821  (SPECPATH は PyInstaller が注入)

# ── Gradio の静的ファイル ─────────────────────────────────────────────────────
gradio_datas = collect_data_files("gradio", include_py_files=False)

# ── アプリデータ ───────────────────────────────────────────────────────────────
app_datas = [
    (str(ROOT / "src" / "icons.jsonl"),         "src"),
    (str(ROOT / "src" / "icons_embeddings.npz"), "src"),
    (str(ROOT / "icons" / "filled"),             "icons/filled"),
    (str(ROOT / "icons" / "outline"),            "icons/outline"),
    (str(ROOT / "LICENSES"),                     "LICENSES"),   # Tabler Icons MIT License
]

a = Analysis(   # noqa: F821
    [str(ROOT / "src" / "svg_viewer.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=gradio_datas + app_datas,
    hiddenimports=[
        "gradio",
        "gradio.components",
        "pystray",
        "rank_bm25",
        "sentence_transformers",
        "sklearn",
        "sklearn.utils._cython_blas",
    ] + collect_submodules("gradio"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)   # noqa: F821

exe = EXE(   # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TablerIconSearcher",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,      # トレイアイコン使用 → コンソール非表示
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon="assets/icon.ico",  # アイコンファイルがある場合はコメント解除
)

coll = COLLECT(   # noqa: F821
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="TablerIconSearcher",
)
