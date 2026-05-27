@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Tabler Icon Searcher

:: ─────────────────────────────────────────────────────────
:: 1. uv の確認 / 自動インストール
:: ─────────────────────────────────────────────────────────
set "UV_BIN=%USERPROFILE%\.local\bin\uv.exe"

where uv >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "UV=uv"
    goto :check_venv
)

if exist "%UV_BIN%" (
    set "UV=%UV_BIN%"
    goto :check_venv
)

echo [setup] uv が見つかりません。公式インストーラーを実行します...
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UV_BIN%" (
    echo [ERROR] uv のインストールに失敗しました。
    echo         手動でインストールしてください: https://docs.astral.sh/uv/
    pause
    exit /b 1
)
set "UV=%UV_BIN%"

:: ─────────────────────────────────────────────────────────
:: 2. 仮想環境・依存関係の確認 / 自動構築
:: ─────────────────────────────────────────────────────────
:check_venv
if not exist ".venv" (
    echo [setup] 初回セットアップ: 依存関係をインストール中...
    echo         （数分かかる場合があります）
    "%UV%" sync
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] 依存関係のインストールに失敗しました。
        pause
        exit /b 1
    )
    echo [setup] セットアップ完了。
)

:: ─────────────────────────────────────────────────────────
:: 3. アプリ起動
:: ─────────────────────────────────────────────────────────
echo Starting Tabler Icon Searcher...
"%UV%" run python src/svg_viewer.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] 起動に失敗しました（終了コード: %ERRORLEVEL%）
    pause
)
