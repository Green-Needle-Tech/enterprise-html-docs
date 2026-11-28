#!/usr/bin/env python3
"""Prepare an Enterprise HTML Document for WeasyPrint A4 PDF generation.

Performs:
1. Mandatory pre-flight enterprise compliance gate (via verify_doc).
2. Safe depth-counting stripping of inline Lucide <svg class="icon"> inside <h2>/<h3>
   (handles attributes like <h2 id="sec-1"> and avoids infinite-loop traps).
3. Removal of <script> blocks (WeasyPrint does not execute JS; warns if unrendered
   <pre class="mermaid"> blocks exist).
4. Print CSS injection (light-mode A4 @page template with text-only @top-center
   running header so the logo stays in-body on page 1 without clipping) OR dark-mode
   preservation (removes destructive @media print overrides, adds @page rules).
5. Scan for WeasyPrint-unsupported CSS (`display: grid` and flex `gap:`).

Usage:
    python3 scripts/prepare_print.py -i DOC-TS-PROJ-2026-1023-01-v1_0_0.html \
        -o DOC-TS-PROJ-2026-1023-01-v1_0_0_print.html [--dark]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from verify_doc import StructureExtractor, verify_document

PRINT_CSS_TEMPLATE = """\
@page {{
  size: A4;
  margin: 18mm 14mm 20mm 14mm;
  @top-center {{
    content: "{running_header}";
    font-size: 7.5pt;
    color: #6B7280;
    border-bottom: 0.5pt solid #D1D5DB;
    padding-bottom: 2mm;
    width: 100%;
  }}
  @bottom-center {{
    content: "Page " counter(page) " of " counter(pages);
    font-size: 7.5pt;
    color: #6B7280;
  }}
}}
@page :first {{
  margin-top: 10mm;
  @top-center {{ content: none; }}
}}

:root {{
  --bg: #FFFFFF; --surface: #F7F7F5; --ink: #1A1A2E; --body: #37352F;
  --muted: #6B7280; --line: #D1D5DB; --line-soft: #EDECE9; --accent: #5333FF;
  --warn: #D97706; --good: #059669; --bad: #DC2626; --info: #2563EB;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', 'Source Sans 3', system-ui, sans-serif;
  color: var(--body); background: #FFFFFF; line-height: 1.45; font-size: 9.5pt;
}}
body {{ padding: 0; max-width: none; margin: 0; }}

header.gnt-header {{
  display: flex; align-items: flex-start; justify-content: space-between;
  padding-bottom: 4mm; border-bottom: 0.75pt solid var(--line); margin-bottom: 5mm;
}}
.gnt-logo {{ height: 10mm; width: auto; max-width: 65mm; display: block; flex-shrink: 0; margin-right: 6mm; }}
.doc-frontmatter {{
  flex: 1; min-width: 0; text-align: right; line-height: 1.35;
  font-size: 7.5pt; color: var(--muted); overflow-wrap: anywhere;
}}
.doc-frontmatter .fm-id {{ font-weight: 600; color: var(--ink); }}
.doc-frontmatter .fm-title {{ font-size: 8.5pt; font-weight: 600; color: var(--ink); }}

h1 {{ font-size: 20pt; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; margin: 0 0 4mm; page-break-after: avoid; break-after: avoid; }}
h2 {{
  font-size: 13pt; font-weight: 600; color: var(--ink); margin: 7mm 0 2.5mm;
  border-bottom: 1pt solid var(--accent); padding-bottom: 1.5mm;
  page-break-after: avoid; break-after: avoid;
}}
h3 {{ font-size: 10.5pt; font-weight: 600; color: var(--ink); margin: 4.5mm 0 1.5mm; page-break-after: avoid; break-after: avoid; }}
h4 {{ font-size: 9.5pt; font-weight: 600; color: var(--ink); margin: 3.5mm 0 1mm; page-break-after: avoid; break-after: avoid; }}
p {{ font-size: 9pt; line-height: 1.5; margin: 1.5mm 0 2.5mm; color: var(--body); }}
ul, ol {{ margin: 1.5mm 0 2.5mm 5mm; font-size: 9pt; }}
li {{ margin-bottom: 1mm; }}
.subtitle {{ color: var(--muted); font-size: 8.5pt; margin: 1.5mm 0 4mm; }}
code {{ font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; background: #F3F4F6; color: #EB5757; padding: 0.4mm 1.2mm; border-radius: 1.5pt; font-size: 84%; }}
pre {{ background: #F7F7F5; border: 0.5pt solid var(--line); border-radius: 2pt; padding: 2.5mm 3mm; margin: 2mm 0 4mm; font-size: 7.8pt; white-space: pre-wrap; word-wrap: break-word; page-break-inside: avoid; }}
pre code {{ background: none; color: var(--ink); padding: 0; font-size: inherit; }}

.icon {{ display: none !important; }}

.legend {{ display: flex; flex-wrap: wrap; margin: 3mm 0 5mm; padding: 2mm 3mm; background: #F9FAFB; border: 0.5pt solid var(--line); border-radius: 2pt; page-break-inside: avoid; }}
.legend-item {{ display: flex; align-items: center; font-size: 8pt; margin-right: 5mm; margin-bottom: 1mm; }}
.dot {{ width: 2mm; height: 2mm; border-radius: 50%; margin-right: 1.5mm; }}

.diagram-card {{ background: #FFFFFF; border: 0.5pt solid var(--line); border-radius: 2pt; padding: 3mm; margin: 2mm 0 4mm; page-break-inside: avoid; break-inside: avoid; }}
.diagram-card svg {{ width: 100%; height: auto; display: block; max-height: 140mm; }}

table {{ width: 100%; border-collapse: collapse; margin: 2mm 0 5mm; font-size: 7.8pt; page-break-inside: auto; }}
th {{ background: #F3F4F6; color: var(--ink); padding: 1.5mm 2mm; text-align: left; font-weight: 600; border: 0.5pt solid var(--line); font-size: 8pt; }}
td {{ padding: 1.5mm 2mm; border: 0.5pt solid var(--line); vertical-align: top; color: var(--body); word-wrap: break-word; overflow-wrap: break-word; }}
tr {{ page-break-inside: avoid; break-inside: avoid; }}

#approval-signoff {{ page-break-inside: avoid; break-inside: avoid; }}
.signoff-table td {{ padding: 5mm 2.5mm; min-height: 10mm; }}

.note, .callout {{
  background: #F7F6F3; border-left: 1.5pt solid var(--warn);
  padding: 2.5mm 3mm; border-radius: 1pt; margin: 2mm 0 4mm;
  font-size: 8.5pt; color: var(--body); page-break-inside: avoid; break-inside: avoid;
}}
.note > .icon, .callout > .icon {{ display: none !important; }}

hr.divider {{ border: none; border-top: 0.5pt solid var(--line); margin: 4mm 0; }}
.doc-footer {{ font-size: 7pt; color: var(--muted); margin-top: 6mm; font-style: italic; border-top: 0.5pt solid var(--line); padding-top: 3mm; }}
"""

DARK_PAGE_CSS_TEMPLATE = """\
@page {{
  size: A4;
  margin: 18mm 14mm 20mm 14mm;
  background: #0D1117;
  @top-center {{
    content: "{running_header}";
    font-size: 7.5pt;
    color: #8B949E;
  }}
  @bottom-center {{
    content: "Page " counter(page) " of " counter(pages);
    font-size: 7.5pt;
    color: #8B949E;
  }}
}}
@page :first {{
  margin-top: 10mm;
  @top-center {{ content: none; }}
}}
#approval-signoff, tr, .diagram-card, .note, .callout {{ page-break-inside: avoid; break-inside: avoid; }}
h1, h2, h3, h4 {{ page-break-after: avoid; break-after: avoid; }}
"""


def strip_icon_svgs(text: str) -> str:
    """Safely remove <svg ... class="...icon...">...</svg> blocks, including nested SVGs."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("<svg", i) and (i + 4 == n or text[i + 4] in " \t\r\n>/"):
            open_end = text.find(">", i)
            if open_end == -1:
                out.append(text[i:])
                break
            open_tag = text[i : open_end + 1]
            # Only strip icon SVGs (class contains 'icon' as a class token)
            if re.search(r'\bclass\s*=\s*["\'][^"\']*\bicon\b[^"\']*["\']', open_tag):
                if open_tag.endswith("/>"):
                    i = open_end + 1
                    continue
                depth = 1
                j = open_end + 1
                while j < n and depth > 0:
                    if text.startswith("<svg", j) and (j + 4 == n or text[j + 4] in " \t\r\n>/"):
                        inner_end = text.find(">", j)
                        if inner_end == -1:
                            j = n
                            break
                        if not text[j : inner_end + 1].endswith("/>"):
                            depth += 1
                        j = inner_end + 1
                    elif text.startswith("</svg>", j):
                        depth -= 1
                        j += 6
                    else:
                        j += 1
                i = j
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def strip_heading_icons(doc: str) -> str:
    """Remove inline SVG icons inside <h2> and <h3> tags (preserving attributes like id=)."""
    def _clean(match: re.Match[str]) -> str:
        tag = match.group(1)
        attrs = match.group(2)
        inner = strip_icon_svgs(match.group(3)).lstrip()
        return f"<{tag}{attrs}>{inner}</{tag}>"

    doc = re.sub(r"<(h[23])(\b[^>]*)>(.*?)</\1>", _clean, doc, flags=re.IGNORECASE | re.DOTALL)
    doc = re.sub(r"(<h[23]\b[^>]*>)\s*</svg>\s*", r"\1", doc, flags=re.IGNORECASE)
    return doc


def strip_media_print_blocks(css: str) -> str:
    """Remove @media print { ... } blocks using brace-depth counting."""
    out: list[str] = []
    i = 0
    n = len(css)
    pattern = re.compile(r"@media\s+print\b", re.IGNORECASE)
    while i < n:
        m = pattern.search(css, i)
        if not m:
            out.append(css[i:])
            break
        out.append(css[i : m.start()])
        brace = css.find("{", m.end())
        if brace == -1:
            out.append(css[m.start() :])
            break
        depth = 1
        j = brace + 1
        while j < n and depth > 0:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        i = j
    return "".join(out)


def scan_weasyprint_css_warnings(doc: str) -> list[str]:
    """Check <style> blocks for CSS features unsupported by WeasyPrint."""
    warnings: list[str] = []
    styles = re.findall(r"<style\b[^>]*>(.*?)</style>", doc, flags=re.IGNORECASE | re.DOTALL)
    css = "\n".join(styles)
    if re.search(r"display\s*:\s*grid\b", css, flags=re.IGNORECASE):
        warnings.append("CSS contains 'display: grid' — WeasyPrint ignores grid entirely; convert to flexbox.")
    if re.search(r"\bgap\s*:", css, flags=re.IGNORECASE):
        warnings.append("CSS contains 'gap:' — WeasyPrint ignores flex gap; replace with child margins.")
    if re.search(r"@media\s*\([^)]*max-width", css, flags=re.IGNORECASE):
        warnings.append("CSS contains bare '@media (max-width: ...)' — wrap in '@media screen and (...)' or remove.")
    return warnings


def prepare_print_html(
    source_path: Path,
    output_path: Path,
    *,
    dark: bool = False,
    skip_preflight: bool = False,
) -> list[str]:
    """Convert screen HTML to WeasyPrint-friendly A4 HTML. Returns list of warnings."""
    warnings: list[str] = []

    if not skip_preflight:
        report = verify_document(source_path)
        if report["status"] != "PASS":
            joined = "\n  ".join(report["errors"])  # type: ignore[arg-type]
            raise ValueError(
                f"Pre-flight enterprise compliance gate FAILED for {source_path}:\n  {joined}"
            )

    doc = source_path.read_text(encoding="utf-8")

    # Detect unrendered Mermaid blocks before stripping scripts
    if re.search(r'<pre\b[^>]*class=["\'][^"\']*\bmermaid\b', doc, flags=re.IGNORECASE):
        if 'data-processed="true"' not in doc:
            warnings.append(
                "Document contains unrendered <pre class='mermaid'> diagrams. "
                "WeasyPrint does NOT execute JavaScript — pre-render via Chromium --dump-dom "
                "before running prepare_print.py / weasyprint."
            )

    # Extract frontmatter info for the text-only @top-center running header
    struct = StructureExtractor()
    struct.feed(doc)
    struct.close()
    if len(struct.frontmatter_fields) >= 3:
        doc_id = struct.frontmatter_fields[0]
        title = struct.frontmatter_fields[1]
        ver = struct.frontmatter_fields[2]
        raw_hdr = f"{doc_id} · {ver} · {title}"
    else:
        raw_hdr = "Enterprise Document"
    running_header = raw_hdr.replace("\\", "\\\\").replace('"', '\\"')

    # 1. Strip inline Lucide icons from headings
    doc = strip_heading_icons(doc)

    # 2. Strip <script> blocks (unused by WeasyPrint; avoids 3.3MB Mermaid JS bloat)
    doc = re.sub(r"<script\b[^>]*>.*?</script>", "", doc, flags=re.IGNORECASE | re.DOTALL)

    # 3. Swap or augment <style> block using lambda (safe against CSS backslashes)
    if dark:
        def _clean_dark_style(match: re.Match[str]) -> str:
            existing = strip_media_print_blocks(match.group(1))
            extra = DARK_PAGE_CSS_TEMPLATE.format(running_header=running_header)
            return f"<style>\n{existing}\n{extra}\n</style>"

        doc, n_sub = re.subn(
            r"<style\b[^>]*>(.*?)</style>",
            _clean_dark_style,
            doc,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    else:
        print_css = PRINT_CSS_TEMPLATE.format(running_header=running_header)
        doc, n_sub = re.subn(
            r"<style\b[^>]*>.*?</style>",
            lambda _: f"<style>\n{print_css}</style>",
            doc,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )

    if n_sub == 0:
        warnings.append("No <style> block found to replace/augment.")

    warnings.extend(scan_weasyprint_css_warnings(doc))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(doc, encoding="utf-8")
    return warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run pre-flight compliance check and prepare print-ready A4 HTML for WeasyPrint."
    )
    parser.add_argument("-i", "--input", required=True, type=Path, help="Source screen HTML path")
    parser.add_argument("-o", "--output", required=True, type=Path, help="Output print HTML path")
    parser.add_argument(
        "--dark",
        action="store_true",
        help="Preserve dark-theme styling (strip @media print override instead of swapping to light CSS)",
    )
    parser.add_argument(
        "--skip-preflight",
        action="store_true",
        help="Skip mandatory enterprise compliance pre-flight check (debug only)",
    )
    args = parser.parse_args(argv)

    try:
        warnings = prepare_print_html(
            args.input,
            args.output,
            dark=args.dark,
            skip_preflight=args.skip_preflight,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Prepared print HTML: {args.output}")
    for w in warnings:
        print(f"  WARN: {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
