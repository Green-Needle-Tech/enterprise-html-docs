#!/usr/bin/env python3
"""Verify rendered Mermaid diagram dimensions via Chromium CDP (low-memory, no Playwright OOM).

Checks every .mermaid-wrapper svg for:
- Mermaid rendered (data-processed="true")
- No syntax error icon (<g class="error-icon">)
- <pre class="mermaid"> did not shrink as a flex child
- SVG does not overflow its container
- Minimum readable dimensions (width >= 200px, height >= 60px)
- Natural-width fill ratio & scale (viewBox-aware so narrow vertical diagrams don't false-fail)
- Aspect ratio <= 10:1

Usage:
    python3 scripts/check_mermaid_sizes.py /root/DOC-AR-PROJ-2026-1023-01-v1_0_0.html
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

MEASURE_JS = r"""
(() => {
  const wrappers = document.querySelectorAll('.mermaid-wrapper');
  const results = [];
  wrappers.forEach((wrapper, i) => {
    const pre = wrapper.querySelector('.mermaid');
    const svg = wrapper.querySelector('svg');
    const container = wrapper.closest('.diagram-card') || wrapper;
    const containerRect = container.getBoundingClientRect();
    const wrapperRect = wrapper.getBoundingClientRect();
    const preRect = pre ? pre.getBoundingClientRect() : { width: 0, height: 0 };
    const issues = [];

    const dataProcessed = pre ? pre.getAttribute('data-processed') : null;
    if (dataProcessed !== 'true') {
      issues.push('not rendered (data-processed != true)');
    }
    if (!svg) {
      issues.push('no <svg> element found inside .mermaid-wrapper');
      results.push({ index: i, status: 'FAIL', issues });
      return;
    }
    if (svg.querySelector('g.error-icon')) {
      issues.push('Mermaid syntax error icon rendered');
    }

    const svgRect = svg.getBoundingClientRect();
    const svgWidth = Math.round(svgRect.width);
    const svgHeight = Math.round(svgRect.height);
    const preWidth = Math.round(preRect.width);
    const wrapperWidth = Math.round(wrapperRect.width);
    const containerWidth = Math.round(containerRect.width);

    const vbAttr = svg.getAttribute('viewBox') || '';
    const vbParts = vbAttr.trim().split(/[\s,]+/).map(Number);
    const vbWidth = vbParts.length === 4 && !Number.isNaN(vbParts[2]) ? vbParts[2] : 0;
    const vbHeight = vbParts.length === 4 && !Number.isNaN(vbParts[3]) ? vbParts[3] : 0;

    if (preWidth < wrapperWidth - 50) {
      issues.push(`shrunken <pre> (${preWidth}px vs wrapper ${wrapperWidth}px — add width:100% on .mermaid)`);
    }
    if (svgWidth > containerWidth + 2) {
      issues.push(`horizontal overflow (svg ${svgWidth}px > container ${containerWidth}px)`);
    }
    if (svgWidth < 200 || svgHeight < 60) {
      issues.push(`too small (${svgWidth}x${svgHeight}px; min 200x60px)`);
    }
    const aspectRatio = svgHeight > 0 ? +(svgWidth / svgHeight).toFixed(2) : 999;
    if (aspectRatio > 10) {
      issues.push(`extreme aspect ratio (${aspectRatio}:1 > 10:1)`);
    }
    let scale = null;
    if (vbWidth > 0) {
      scale = +(svgWidth / vbWidth).toFixed(2);
      if (vbWidth > 400 && scale < 0.35) {
        issues.push(`over-shrunk (scale ${scale} < 0.35 on viewBox width ${Math.round(vbWidth)})`);
      }
      const targetWidth = Math.min(vbWidth, wrapperWidth);
      if (targetWidth > 0 && svgWidth < targetWidth * 0.8) {
        issues.push(`undersized (${svgWidth}px < 80% of target ${Math.round(targetWidth)}px)`);
      }
    }

    results.push({
      index: i,
      status: issues.length === 0 ? 'PASS' : 'FAIL',
      svgWidth,
      svgHeight,
      preWidth,
      wrapperWidth,
      containerWidth,
      viewBox: vbAttr,
      scale,
      aspectRatio,
      dataProcessed,
      issues
    });
  });
  return JSON.stringify(results);
})()
"""


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _find_chromium() -> str:
    for name in ("chromium-browser", "chromium", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("No Chromium/Chrome binary found on PATH.")


async def _measure_via_cdp(page_ws: str, file_url: str, wait_seconds: float) -> list[dict[str, object]]:
    try:
        import websockets  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Python 'websockets' package is required for CDP checks (pip install websockets)."
        ) from exc

    async with websockets.connect(page_ws, max_size=16 * 1024 * 1024) as ws:
        await ws.send(json.dumps({"id": 1, "method": "Page.enable"}))
        await ws.recv()
        await ws.send(json.dumps({"id": 2, "method": "Page.navigate", "params": {"url": file_url}}))
        await asyncio.sleep(wait_seconds)
        await ws.send(
            json.dumps(
                {
                    "id": 3,
                    "method": "Runtime.evaluate",
                    "params": {"expression": MEASURE_JS, "returnByValue": True},
                }
            )
        )
        while True:
            msg = json.loads(await ws.recv())
            if msg.get("id") == 3:
                val = msg.get("result", {}).get("result", {}).get("value", "[]")
                return json.loads(val)


def run_check(html_path: Path, wait_seconds: float = 8.0, viewport: str = "1280,900") -> list[dict[str, object]]:
    chromium = _find_chromium()
    port = _find_free_port()
    proc = subprocess.Popen(
        [
            chromium,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            f"--window-size={viewport}",
            f"--remote-debugging-port={port}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        page_ws = ""
        deadline = time.time() + 15.0
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://localhost:{port}/json", timeout=2) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                if pages:
                    page_ws = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.5)
        if not page_ws:
            raise RuntimeError(f"Chromium CDP endpoint did not come up on localhost:{port}.")

        file_url = html_path.resolve().as_uri()
        return asyncio.run(_measure_via_cdp(page_ws, file_url, wait_seconds))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Mermaid diagram rendered sizes via Chromium CDP.")
    parser.add_argument("html_path", type=Path, help="Path to rendered HTML file (readable by Chromium)")
    parser.add_argument("--wait", type=float, default=8.0, help="Seconds to wait for Mermaid render (default: 8)")
    parser.add_argument("--viewport", default="1280,900", help="Chromium window size W,H (default: 1280,900)")
    args = parser.parse_args(argv)

    if not args.html_path.is_file():
        print(f"ERROR: File not found: {args.html_path}", file=sys.stderr)
        return 1

    try:
        results = run_check(args.html_path, wait_seconds=args.wait, viewport=args.viewport)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(results, indent=2))
    if not results:
        print("WARN: No .mermaid-wrapper elements found.", file=sys.stderr)
        return 0
    return 0 if all(r.get("status") == "PASS" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
