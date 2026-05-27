"""Tabler Icon Searcher — Gradio UI with BM25 + BGE-M3 hybrid search.

Start : uv run python src/svg_viewer.py
Needs : src/icons.jsonl  src/icons_embeddings.npz
"""
from __future__ import annotations

import os
# キャッシュ済みモデルのみ使用 — HuggingFace への接続を完全に無効化
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

import base64
import json
import signal
import time
from pathlib import Path

import gradio as gr
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

# ── パス設定 ──────────────────────────────────────────────────────────────────
ROOT           = Path(__file__).parent.parent
JSONL_PATH     = ROOT / "src" / "icons.jsonl"
EMB_PATH       = ROOT / "src" / "icons_embeddings.npz"

# ── アイコンデータ読み込み ─────────────────────────────────────────────────────
print("Loading icons.jsonl ...", flush=True)
_entries: list[dict] = [
    json.loads(line)
    for line in JSONL_PATH.read_text(encoding="utf-8").splitlines()
    if line.strip()
]
print(f"  {len(_entries)} entries", flush=True)

# ── BM25 インデックス ──────────────────────────────────────────────────────────
print("Building BM25 index ...", flush=True)
_tokenized = [e["search"]["bm25_text"].lower().split() for e in _entries]
_bm25 = BM25Okapi(_tokenized)

# ── Embedding 読み込み ────────────────────────────────────────────────────────
print("Loading embeddings ...", flush=True)
_npz = np.load(EMB_PATH, allow_pickle=True)
_embeddings: np.ndarray = _npz["embeddings"].astype(np.float32)   # (N, dim)
print(f"  shape={_embeddings.shape}", flush=True)

# ── BGE-M3 クエリ用モデル ─────────────────────────────────────────────────────
print("Loading BAAI/bge-m3 ...", flush=True)
t0 = time.time()
try:
    _model = SentenceTransformer("BAAI/bge-m3", local_files_only=True)
except Exception:
    # キャッシュなし（初回起動）→ ネットワーク経由でダウンロード
    print("  キャッシュなし — 初回ダウンロード中 (約 600MB)...", flush=True)
    os.environ.pop("TRANSFORMERS_OFFLINE", None)
    os.environ.pop("HF_DATASETS_OFFLINE", None)
    _model = SentenceTransformer("BAAI/bge-m3")
    # 次回から再びオフラインモードを有効にする
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"
print(f"  Loaded in {time.time()-t0:.1f}s", flush=True)

# ── SVG キャッシュ ─────────────────────────────────────────────────────────────
_svg_cache: dict[str, str] = {}   # file_path -> base64


def _get_svg_b64(file_path: str) -> str | None:
    """SVG ファイルを base64 に変換してキャッシュする。"""
    if file_path in _svg_cache:
        return _svg_cache[file_path]
    path = ROOT / file_path
    if not path.exists():
        return None
    b64 = base64.b64encode(path.read_bytes()).decode()
    _svg_cache[file_path] = b64
    return b64


# ── RRF 融合 ──────────────────────────────────────────────────────────────────
def _rrf(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion で複数ランキングを統合する。"""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


# ── ダウンロード JavaScript (js_on_load で event delegation) ─────────────────────
# Gradio 6 は gr.HTML の HTML 値から onclick を除去するため、
# data-dl / data-size 属性 + js_on_load のイベント委譲方式を使う。
_JS_ON_LOAD = """
element.addEventListener('click', function(e) {
    var btn = e.target.closest('[data-dl]');
    if (!btn) return;
    var ic = btn.closest('.ic');
    var b64 = ic.querySelector('.ic-img').src.split(',')[1];
    var name = ic.dataset.name;
    var dlType = btn.dataset.dl;
    var size = parseInt(btn.dataset.size || '512');
    if (dlType === 'svg') {
        var bin = atob(b64), arr = new Uint8Array(bin.length);
        for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        var url = URL.createObjectURL(new Blob([arr], {type:'image/svg+xml'}));
        var a = document.createElement('a');
        a.href = url; a.download = name + '.svg';
        document.body.appendChild(a); a.click();
        document.body.removeChild(a);
        setTimeout(function(){ URL.revokeObjectURL(url); }, 2000);
    } else if (dlType === 'png') {
        var img = new Image();
        img.onload = function() {
            var c = document.createElement('canvas');
            c.width = c.height = size;
            c.getContext('2d').drawImage(img, 0, 0, size, size);
            c.toBlob(function(blob) {
                var url2 = URL.createObjectURL(blob);
                var a2 = document.createElement('a');
                a2.href = url2; a2.download = name + '.png';
                document.body.appendChild(a2); a2.click();
                document.body.removeChild(a2);
                setTimeout(function(){ URL.revokeObjectURL(url2); }, 2000);
            }, 'image/png');
        };
        img.src = 'data:image/svg+xml;base64,' + b64;
    }
});
"""

# ── 検索ロジック ──────────────────────────────────────────────────────────────
def search(query: str, top_n: int, bm25_weight: float, png_size: str = "512") -> str:
    """
    ハイブリッド検索（BM25 + BGE-M3 Semantic）を実行して HTML グリッドを返す。

    Parameters
    ----------
    query       : 検索クエリ（日本語・英語どちらでも可）
    top_n       : 表示件数
    bm25_weight : BM25 の重み（0=セマンティックのみ、1=BM25のみ）
    png_size    : ダウンロード PNG のサイズ文字列（"256"/"512"/"1024"/"2048"）
    """
    query = query.strip()
    if not query:
        return "<p style='color:#888'>検索語を入力してください</p>"

    top_n  = max(1, min(int(top_n), 500))
    png_px = int(png_size)

    # ── BM25 スコア ──────────────────────────────────────────────────────────
    bm25_scores = _bm25.get_scores(query.lower().split())
    bm25_rank   = list(np.argsort(bm25_scores)[::-1])

    # ── セマンティック スコア ─────────────────────────────────────────────────
    q_emb      = _model.encode([query], normalize_embeddings=True)[0].astype(np.float32)
    sem_scores = _embeddings @ q_emb
    sem_rank   = list(np.argsort(sem_scores)[::-1])

    # ── RRF 融合（重みに応じてランキングを複数回投票） ──────────────────────────
    bm25_copies = max(1, round(bm25_weight * 10))
    sem_copies  = max(1, round((1 - bm25_weight) * 10))
    fused       = _rrf([bm25_rank] * bm25_copies + [sem_rank] * sem_copies)
    top_indices = [idx for idx, _ in fused[:top_n]]

    # ── HTML グリッド生成 ─────────────────────────────────────────────────────
    cards: list[str] = []
    for idx in top_indices:
        entry = _entries[idx]
        b64   = _get_svg_b64(entry["file_path"])
        if b64 is None:
            continue
        name        = entry["name"]
        variant     = "filled" if "filled" in entry["file_path"] else "outline"
        badge_color = "#1a73e8" if variant == "filled" else "#5f6368"
        primary_ja  = ", ".join(entry["semantics"].get("primary_ja", [name])[:3])

        _btn = (
            "font-size:8px;padding:2px 7px;border:none;border-radius:3px;"
            "cursor:pointer;font-weight:600;line-height:1.6;"
        )
        card = (
            # カード外枠 — .ic + data-name で JS がアイコン名を取得
            f'<div class="ic" data-name="{name}" style="'
            f'display:inline-flex;flex-direction:column;align-items:center;'
            f'width:108px;margin:5px;padding:8px 4px 6px;'
            f'border:1px solid #e0e0e0;border-radius:8px;background:#fff;'
            f'box-shadow:0 1px 3px rgba(0,0,0,.08);vertical-align:top;'
            f'" title="{name}&#10;{primary_ja}">'
            # アイコン画像 — .ic-img クラスで JS が src から b64 を取得
            f'<img class="ic-img" src="data:image/svg+xml;base64,{b64}" '
            f'width="48" height="48" style="flex-shrink:0"/>'
            f'<span style="font-size:9px;color:#333;text-align:center;'
            f'word-break:break-all;line-height:1.3;margin-top:4px;'
            f'max-width:100px;overflow:hidden;display:-webkit-box;'
            f'-webkit-line-clamp:2;-webkit-box-orient:vertical;">{name}</span>'
            f'<span style="font-size:8px;color:#fff;background:{badge_color};'
            f'border-radius:3px;padding:0 3px;margin-top:3px;">{variant}</span>'
            # ダウンロードボタン行 (data 属性 + js_on_load event delegation)
            f'<div style="display:flex;gap:3px;margin-top:5px;">'
            f'<button style="{_btn}background:#e3f2fd;color:#1565c0;" '
            f'data-dl="svg" '
            f'title="SVG をダウンロード">SVG</button>'
            f'<button style="{_btn}background:#e8f5e9;color:#2e7d32;" '
            f'data-dl="png" data-size="{png_px}" '
            f'title="PNG {png_px}px をダウンロード">PNG</button>'
            f'</div>'
            f'</div>'
        )
        cards.append(card)

    if not cards:
        return "<p style='color:#888'>結果が見つかりませんでした</p>"

    header = (
        f'<p style="font-size:12px;color:#666;margin:0 0 8px 0">'
        f'<b>{len(cards)}</b> 件表示'
        f'&nbsp;|&nbsp;BM25 重み: {bm25_weight:.1f}'
        f'&nbsp;|&nbsp;PNG: {png_px}px'
        f'</p>'
    )
    grid = (
        '<div style="display:flex;flex-wrap:wrap;gap:0;line-height:normal">'
        + "".join(cards)
        + "</div>"
    )
    return header + grid


# ── Gradio UI ─────────────────────────────────────────────────────────────────
CSS = """
footer { display: none !important; }
.ic button:hover { filter: brightness(0.9); }
"""

with gr.Blocks(title="Tabler Icon Searcher") as app:
    gr.Markdown("## Tabler Icon Searcher")
    gr.Markdown(
        "BGE-M3 セマンティック検索 + BM25 ハイブリッド。"
        "日本語・英語どちらでも検索できます。  \n"
        "各アイコンの **SVG** / **PNG** ボタンでファイルを直接ダウンロードできます。"
    )

    with gr.Row():
        query_box  = gr.Textbox(
            label="検索クエリ",
            placeholder="例: ログイン / login / 矢印 下向き / warning triangle",
            scale=5,
            autofocus=True,
        )
        top_n_box  = gr.Number(
            label="Top N",
            value=30,
            minimum=1,
            maximum=500,
            step=5,
            scale=1,
        )
        png_size_dd = gr.Dropdown(
            label="PNG サイズ (px)",
            choices=["256", "512", "1024", "2048"],
            value="512",
            scale=1,
        )
        search_btn = gr.Button("検索", variant="primary", scale=1)

    with gr.Accordion("詳細設定", open=False):
        bm25_slider = gr.Slider(
            label="BM25 重み  (0 = セマンティックのみ  /  1 = BM25 のみ)",
            minimum=0.0,
            maximum=1.0,
            value=0.5,
            step=0.1,
        )

    result_html = gr.HTML(js_on_load=_JS_ON_LOAD)

    with gr.Row():
        stop_btn = gr.Button("⏹ サーバー停止", variant="stop", scale=1, size="sm")

    def _stop_server():
        os.kill(os.getpid(), signal.SIGTERM)

    stop_btn.click(fn=_stop_server, inputs=[], outputs=[])

    _inputs = [query_box, top_n_box, bm25_slider, png_size_dd]

    query_box.submit(fn=search, inputs=_inputs, outputs=result_html)
    search_btn.click(fn=search, inputs=_inputs, outputs=result_html)

if __name__ == "__main__":
    try:
        import threading
        import webbrowser
        import pystray
        from PIL import Image as _PILImage

        # ── トレイアイコン用の簡易画像（16×16 青色正方形） ─────────────────────
        def _make_icon_image() -> _PILImage.Image:
            img = _PILImage.new("RGB", (64, 64), color=(26, 115, 232))
            return img

        URL = "http://127.0.0.1:7860"

        def _open_browser(_icon=None, _item=None):
            webbrowser.open(URL)

        def _quit(_icon, _item):
            _icon.stop()
            os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("ブラウザで開く", _open_browser, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("終了", _quit),
        )
        tray = pystray.Icon(
            "TablerIconSearcher",
            _make_icon_image(),
            "Tabler Icon Searcher\nhttp://127.0.0.1:7860",
            menu,
        )

        # Gradio をバックグラウンドスレッドで起動
        def _run_gradio():
            app.launch(inbrowser=True, css=CSS, theme=gr.themes.Soft())

        threading.Thread(target=_run_gradio, daemon=True).start()
        tray.run()          # メインスレッドでトレイアイコンを実行

    except ImportError:
        # pystray 未インストール時はコンソールモードで起動
        app.launch(inbrowser=True, css=CSS, theme=gr.themes.Soft())
