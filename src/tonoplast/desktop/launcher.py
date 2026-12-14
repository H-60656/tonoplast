"""Desktop window launcher and frozen PyInstaller entrypoint for Tonoplast."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from typing import Sequence
import urllib.error
import urllib.request
import webbrowser

from tonoplast.desktop.workspaces import (
    resolve_workspace_paths,
    set_active_workspace_slug,
)


def find_free_port(host: str = "127.0.0.1") -> int:
    """Reserve and return an available localhost TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return int(sock.getsockname()[1])


def wait_for_http_ready(url: str, *, timeout_s: float = 30.0, poll_interval_s: float = 0.35) -> bool:
    """Poll a local health endpoint directly (bypassing proxies) until HTTP 200 or timeout."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with opener.open(url, timeout=2.0) as resp:
                if 200 <= int(resp.status) < 400:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(poll_interval_s)
    return False


def build_server_command(
    *,
    data_dir: Path,
    db_path: Path,
    host: str,
    api_port: int,
    ui_port: int,
    demo_mode: bool,
    enable_api: bool,
) -> list[str]:
    """Construct the child server command cleanly for source Python or frozen binaries."""
    serve_args = [
        "serve",
        "--data-dir",
        str(data_dir),
        "--db-path",
        str(db_path),
        "--host",
        host,
        "--api-port",
        str(api_port),
        "--ui-port",
        str(ui_port),
    ]
    if demo_mode:
        serve_args.append("--demo")
    if not enable_api:
        serve_args.append("--no-api")

    if getattr(sys, "frozen", False):
        return [sys.executable, "--desktop-server", *serve_args]
    return [sys.executable, "-m", "tonoplast.cli", *serve_args]


def _terminate_process(proc: subprocess.Popen[bytes] | subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=6.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3.0)


def launch_desktop(
    *,
    workspace: str | None = None,
    demo_mode: bool = False,
    browser_only: bool = False,
    enable_api: bool = True,
    host: str = "127.0.0.1",
    api_port: int | None = None,
    ui_port: int | None = None,
) -> int:
    """Start local DuckDB + FastAPI + UI in persistent desktop storage and open window."""
    ws = resolve_workspace_paths(workspace, create=True)
    set_active_workspace_slug(ws.slug)

    resolved_api_port = api_port if api_port is not None else find_free_port(host)
    resolved_ui_port = ui_port if ui_port is not None else find_free_port(host)
    if resolved_ui_port == resolved_api_port:
        resolved_ui_port = find_free_port(host)

    env = os.environ.copy()
    env["TONOPLAST_DESKTOP_MODE"] = "true"
    env["TONOPLAST_DEMO_MODE"] = "true" if demo_mode else "false"
    env["TONOPLAST_FACILITY_NAME"] = ws.display_name
    env["DATA_OUTPUT_DIR"] = str(ws.raw_dir)
    env["TONOPLAST_DB_PATH"] = str(ws.db_path)
    env.setdefault("STREAMLIT_SECRETS_FILES", str(ws.root_dir / "secrets.toml"))

    cmd = build_server_command(
        data_dir=ws.raw_dir,
        db_path=ws.db_path,
        host=host,
        api_port=resolved_api_port,
        ui_port=resolved_ui_port,
        demo_mode=demo_mode,
        enable_api=enable_api,
    )

    popen_kwargs: dict[str, object] = {"env": env}
    if sys.platform == "win32" and not browser_only:
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    proc = subprocess.Popen(cmd, **popen_kwargs)  # noqa: S603
    ui_url = f"http://{host}:{resolved_ui_port}"
    health_url = f"{ui_url}/_stcore/health"

    try:
        if not wait_for_http_ready(health_url, timeout_s=35.0):
            print(f"[Tonoplast Desktop] Timed out waiting for local UI at {health_url}", file=sys.stderr)
            return 1

        use_webview = False
        webview_mod = None
        if not browser_only:
            try:
                import webview as _webview

                webview_mod = _webview
                use_webview = True
            except ImportError:
                use_webview = False

        if use_webview and webview_mod is not None:
            webview_mod.create_window(
                f"Tonoplast — {ws.display_name}",
                ui_url,
                width=1380,
                height=880,
                min_size=(1024, 680),
            )
            webview_mod.start()
            return 0

        print(f"[Tonoplast Desktop] Ready at {ui_url} (workspace='{ws.slug}', db='{ws.db_path}')")
        webbrowser.open(ui_url)
        while proc.poll() is None:
            time.sleep(0.5)
        return int(proc.returncode or 0)
    except KeyboardInterrupt:
        return 0
    finally:
        _terminate_process(proc)


def build_desktop_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tonoplast-desktop",
        description="Launch Tonoplast as a local-first desktop application.",
    )
    parser.add_argument(
        "--workspace",
        default=None,
        help="Persistent plant workspace name or slug (defaults to last active workspace).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Start with synthetic plant sample data instead of an empty workspace.",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Open in default OS web browser instead of native webview window.",
    )
    parser.add_argument(
        "--no-api",
        action="store_true",
        help="Disable background REST API server on localhost.",
    )
    parser.add_argument("--api-port", type=int, default=None, help="Bind specific API port.")
    parser.add_argument("--ui-port", type=int, default=None, help="Bind specific UI port.")
    return parser


def _ensure_stdio_for_frozen_gui() -> None:
    """Guarantee non-None stdout/stderr when running as a Windows windowed executable."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        from tonoplast.desktop.workspaces import get_desktop_home

        log_path = get_desktop_home() / "desktop.log"
        stream = open(log_path, "a", encoding="utf-8")
    except Exception:
        stream = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = stream  # type: ignore[assignment]
    if sys.stderr is None:
        sys.stderr = stream  # type: ignore[assignment]


def main(argv: Sequence[str] | None = None) -> int:
    """Entrypoint supporting frozen desktop worker dispatch (`--desktop-server`) and GUI boot."""
    _ensure_stdio_for_frozen_gui()
    raw_argv = list(argv) if argv is not None else list(sys.argv[1:])
    if raw_argv and raw_argv[0] == "--desktop-server":
        from tonoplast.cli import main as cli_main

        return cli_main(raw_argv[1:])

    args = build_desktop_parser().parse_args(raw_argv)
    return launch_desktop(
        workspace=args.workspace,
        demo_mode=args.demo,
        browser_only=args.browser,
        enable_api=not args.no_api,
        api_port=args.api_port,
        ui_port=args.ui_port,
    )


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    raise SystemExit(main())
