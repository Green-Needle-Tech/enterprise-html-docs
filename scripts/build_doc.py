#!/usr/bin/env python3
"""Inject inline assets (GNT logo base64 + optional Mermaid.js) into a scratch HTML document.

Usage:
    python3 scripts/build_doc.py -i /root/.hermes/cache/scratch/draft.html \
        -o /root/enterprise-document/PROJ/DOC-TS-PROJ-2026-1023-01-v1_0_0.html \
        [--theme light|dark] [--logo PATH] [--mermaid PATH]
"""

from __future__ import annotations

import argparse
import base64
import re
import sys
from pathlib import Path

DEFAULT_LOGO_PATH = Path("/root/assets/GNT_logo_clean_lightmode.svg")
DEFAULT_MERMAID_PATH = Path("/root/assets/mermaid.min.js")
LOGO_MARKER = "LOGO_B64"
MERMAID_MARKER = "MERMAID_JS"


def encode_logo_b64(logo_path: Path, theme: str = "light", dark_color: str = "#E6EDF3") -> str:
    """Read the tight-viewBox lightmode GNT SVG and return base64.

    For dark backgrounds, recolor black fills in the lightmode SVG instead of
    using the darkmode SVG (which has a full A4 canvas viewBox).
    """
    if not logo_path.is_file():
        raise FileNotFoundError(f"Logo SVG not found: {logo_path}")

    if theme == "dark":
        svg_text = logo_path.read_text(encoding="utf-8")
        # Prefer exact class rule, fall back to flexible fill:black match.
        replaced, count = re.subn(
            r"(\.fil3\s*\{[^}]*?\bfill\s*:\s*)black\b",
            rf"\g<1>{dark_color}",
            svg_text,
        )
        if count == 0:
            replaced, count = re.subn(
                r"(\bfill\s*:\s*)black\b",
                rf"\g<1>{dark_color}",
                svg_text,
            )
        if count == 0:
            raise ValueError(
                f"Could not find 'fill:black' rule in {logo_path} to recolor for dark theme."
            )
        raw_bytes = replaced.encode("utf-8")
    elif theme == "light":
        raw_bytes = logo_path.read_bytes()
    else:
        raise ValueError(f"Unsupported theme: {theme!r} (expected 'light' or 'dark')")

    return base64.b64encode(raw_bytes).decode("ascii")


def load_mermaid_js(mermaid_path: Path) -> str:
    """Read Mermaid.js bundle and defensively escape closing </script sequences."""
    if not mermaid_path.is_file():
        raise FileNotFoundError(
            f"Mermaid bundle not found: {mermaid_path}. "
            "Download once: curl -sL -o /root/assets/mermaid.min.js "
            "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"
        )
    bundle = mermaid_path.read_text(encoding="utf-8")
    return re.sub(r"</script", r"<\/script", bundle, flags=re.IGNORECASE)


def inject_assets(
    doc: str,
    *,
    logo_path: Path | None = DEFAULT_LOGO_PATH,
    mermaid_path: Path | None = DEFAULT_MERMAID_PATH,
    theme: str = "light",
    dark_color: str = "#E6EDF3",
    skip_logo: bool = False,
) -> tuple[str, dict[str, object]]:
    """Replace LOGO_B64 and optional MERMAID_JS placeholders with exact count assertions."""
    stats: dict[str, object] = {"logo_injected": False, "mermaid_injected": False}

    if not skip_logo:
        logo_count = doc.count(LOGO_MARKER)
        if logo_count != 1:
            raise ValueError(
                f"Expected exactly 1 '{LOGO_MARKER}' placeholder in scratch HTML, found {logo_count}."
            )
        assert logo_path is not None
        b64 = encode_logo_b64(logo_path, theme=theme, dark_color=dark_color)
        doc = doc.replace(LOGO_MARKER, b64, 1)
        stats["logo_injected"] = True
        stats["logo_b64_bytes"] = len(b64)

    mermaid_count = doc.count(MERMAID_MARKER)
    if mermaid_count > 1:
        raise ValueError(
            f"Expected at most 1 '{MERMAID_MARKER}' placeholder in scratch HTML, found {mermaid_count}."
        )
    if mermaid_count == 1:
        if mermaid_path is None:
            raise ValueError(f"Found '{MERMAID_MARKER}' placeholder but --mermaid path was not provided.")
        bundle = load_mermaid_js(mermaid_path)
        doc = doc.replace(MERMAID_MARKER, bundle, 1)
        stats["mermaid_injected"] = True
        stats["mermaid_bytes"] = len(bundle)

    return doc, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inject inline GNT logo and optional Mermaid.js bundle into enterprise HTML."
    )
    parser.add_argument("-i", "--input", required=True, type=Path, help="Scratch HTML file path")
    parser.add_argument("-o", "--output", required=True, type=Path, help="Final output HTML file path")
    parser.add_argument(
        "--logo",
        type=Path,
        default=DEFAULT_LOGO_PATH,
        help=f"Lightmode GNT logo SVG path (default: {DEFAULT_LOGO_PATH})",
    )
    parser.add_argument(
        "--mermaid",
        type=Path,
        default=DEFAULT_MERMAID_PATH,
        help=f"Mermaid.js bundle path (default: {DEFAULT_MERMAID_PATH})",
    )
    parser.add_argument(
        "--theme",
        choices=("light", "dark"),
        default="light",
        help="Document theme for logo coloring (default: light)",
    )
    parser.add_argument(
        "--dark-logo-color",
        default="#E6EDF3",
        help="Fill color replacing black text in dark theme logo (default: #E6EDF3)",
    )
    parser.add_argument(
        "--skip-logo",
        action="store_true",
        help="Skip LOGO_B64 injection (for testing or pre-embedded files)",
    )
    args = parser.parse_args(argv)

    try:
        doc = args.input.read_text(encoding="utf-8")
        built, stats = inject_assets(
            doc,
            logo_path=args.logo,
            mermaid_path=args.mermaid,
            theme=args.theme,
            dark_color=args.dark_logo_color,
            skip_logo=args.skip_logo,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(built, encoding="utf-8")
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    size_kb = args.output.stat().st_size / 1024
    print(
        f"Built {args.output} ({size_kb:.1f} KB) | "
        f"logo={stats['logo_injected']} | mermaid={stats['mermaid_injected']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
