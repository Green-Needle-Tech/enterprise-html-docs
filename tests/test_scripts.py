"""Unit tests for enterprise-html-docs helper scripts."""

from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import build_doc  # noqa: E402
import check_mermaid_sizes  # noqa: E402
import extract_prose  # noqa: E402
import prepare_print  # noqa: E402
import verify_doc  # noqa: E402

SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 7826 1663">'
    "<style>.fil3 {fill:black;fill-rule:nonzero}</style>"
    '<rect class="fil3" width="100" height="100"/></svg>'
)

SAMPLE_LOGO_B64 = base64.b64encode(SAMPLE_SVG.encode("utf-8")).decode("ascii")


def make_valid_doc(
    *,
    doc_id: str = "DOC-TS-DEMO-2026-1023-01",
    title: str = "Demo Architecture Spec",
    version: str = "v1_0_0",
    body_extra: str = "",
    style_extra: str = "",
    script_block: str = "",
    logo_src: str | None = None,
) -> str:
    src = logo_src if logo_src is not None else f"data:image/svg+xml;base64,{SAMPLE_LOGO_B64}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />
  <title>{doc_id} — {title} ({version})</title>
  <style>
    :root {{ --bg: #FFFFFF; --surface: #F7F7F5; --ink: #1A1A2E; --body: #37352F; --accent: #5333FF; }}
    body {{ background: var(--bg); color: var(--body); }}
    {style_extra}
  </style>
</head>
<body>
  <header class="gnt-header">
    <img src="{src}" class="gnt-logo" alt="GNT" />
    <div class="doc-frontmatter">
      <div class="fm-id">{doc_id}</div>
      <div class="fm-title">{title}</div>
      <div class="fm-version">Version {version}</div>
      <div class="fm-date">2026-10-23</div>
      <div class="fm-project">Project: DEMO</div>
      <div class="fm-status">Status: Draft — For Review</div>
      <div class="fm-author">Prepared By: Alex Tan</div>
    </div>
  </header>

  <h1>{title}</h1>

  <section id="overview">
    <h2 id="sec-1"><svg class="icon" viewBox="0 0 24 24"><path d="M4 6h16"/></svg> 1. Overview</h2>
    <p>This specification defines the system architecture &amp; interfaces for <a href="https://example.com/rfc">RFC-123</a>.</p>
    <p>Jira status <code>TO DO</code> tickets remain in backlog.</p>
    {body_extra}
  </section>

  <section id="approval-signoff">
    <h2 id="sec-2"><svg viewBox="0 0 24 24" class="icon"><path d="M5 12l5 5L20 7"/></svg> 2. Approval &amp; Sign-Off</h2>
    <table class="signoff-table">
      <thead>
        <tr><th>Role</th><th>Name</th><th>Signature</th><th>Remarks</th><th>Date</th></tr>
      </thead>
      <tbody>
        <tr><td>Solution Architect</td><td></td><td></td><td></td><td></td></tr>
        <tr><td>Project Manager</td><td></td><td></td><td></td><td></td></tr>
      </tbody>
    </table>
  </section>

  <section id="glossary">
    <h2 id="sec-3"><svg class="icon" viewBox="0 0 24 24"><path d="M2 3h6"/></svg> 3. Glossary</h2>
    <table>
      <thead><tr><th>Term</th><th>Definition</th></tr></thead>
      <tbody><tr><td>API</td><td>Application Programming Interface</td></tr></tbody>
    </table>
  </section>

  <section id="version-history">
    <h2 id="sec-4"><svg class="icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg> 4. Version History</h2>
    <table>
      <thead><tr><th>Version</th><th>Date</th><th>Author</th><th>Changes</th></tr></thead>
      <tbody><tr><td><strong>{version}</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr></tbody>
    </table>
  </section>
  {script_block}
</body>
</html>
"""


class TestBuildDoc(unittest.TestCase):
    def test_inject_light_logo_and_mermaid_with_script_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            logo = t / "logo.svg"
            logo.write_text(SAMPLE_SVG, encoding="utf-8")
            mermaid = t / "mermaid.min.js"
            mermaid.write_text('var s = "</script><script>alert(1)";', encoding="utf-8")

            draft = make_valid_doc(
                logo_src="data:image/svg+xml;base64,LOGO_B64",
                script_block="<script>MERMAID_JS</script>",
            )
            built, stats = build_doc.inject_assets(draft, logo_path=logo, mermaid_path=mermaid, theme="light")
            self.assertTrue(stats["logo_injected"])
            self.assertTrue(stats["mermaid_injected"])
            self.assertNotIn("LOGO_B64", built)
            self.assertNotIn("MERMAID_JS", built)
            self.assertIn(r"<\/script>", built)
            self.assertIn(SAMPLE_LOGO_B64, built)

    def test_inject_dark_logo_recolors_black_fill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / "logo.svg"
            logo.write_text(SAMPLE_SVG, encoding="utf-8")
            b64 = build_doc.encode_logo_b64(logo, theme="dark", dark_color="#E6EDF3")
            decoded = base64.b64decode(b64).decode("utf-8")
            self.assertIn("fill:#E6EDF3", decoded)
            self.assertNotIn("fill:black", decoded)

    def test_missing_logo_placeholder_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / "logo.svg"
            logo.write_text(SAMPLE_SVG, encoding="utf-8")
            with self.assertRaises(ValueError):
                build_doc.inject_assets("<html><body>no marker</body></html>", logo_path=logo)


class TestVerifyDoc(unittest.TestCase):
    def test_valid_document_passes_all_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            # Include a Mermaid-like <script> containing "<iframe" and "TODO" to confirm Pitfall 8/10 immunity.
            script = '<script>const fake = "<iframe src=x></iframe> TODO TBD";</script>'
            path.write_text(make_valid_doc(script_block=script), encoding="utf-8")
            report = verify_doc.verify_document(
                path, from_markdown=True, theme_check="light", expected_h2=4
            )
            self.assertEqual(report["status"], "PASS", msg=report["errors"])
            self.assertEqual(report["h2_count"], 4)
            self.assertEqual(report["errors"], [])

    def test_catches_unescaped_angle_bracket_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            path.write_text(make_valid_doc(body_extra="<p>Run <code>cmd <prompt></code></p>"), encoding="utf-8")
            report = verify_doc.verify_document(path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("tag-balance" in e and "prompt" in e for e in report["errors"]))

    def test_catches_markdown_remnants_and_h1_in_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            doc = make_valid_doc(body_extra="<p>This has **bold** and `tick` left over.</p>")
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path, from_markdown=True)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("bold syntax" in e for e in report["errors"]))
            self.assertTrue(any("inline code backtick" in e for e in report["errors"]))

    def test_catches_external_img_and_iris_spm_and_dark_remnant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            doc = make_valid_doc(
                body_extra='<img src="https://cdn.example.com/pic.png" /><p>Migrated from Iris-SPM.</p>',
                style_extra=".bad { background: #0D1117; }",
            )
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path, theme_check="light")
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("external <img" in e for e in report["errors"]))
            self.assertTrue(any("Iris-SPM" in e for e in report["errors"]))
            self.assertTrue(any("#0D1117" in e for e in report["errors"]))

    def test_catches_non_blank_signoff_cells(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            doc = make_valid_doc().replace(
                "<tr><td>Project Manager</td><td></td><td></td><td></td><td></td></tr>",
                "<tr><td>Project Manager</td><td>Jane</td><td></td><td></td><td></td></tr>",
            )
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("must leave ['name'] blank" in e for e in report["errors"]))

    def test_version_history_descending_order_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_10_0.html"
            doc = make_valid_doc(version="v1_10_0").replace(
                "<tbody><tr><td><strong>v1_10_0</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr></tbody>",
                "<tbody>"
                "<tr><td><strong>v1.10.0</strong></td><td>2026-10-25</td><td>Alex Tan</td><td>Multi-digit minor</td></tr>"
                "<tr><td>v1.2.0</td><td>2026-10-24</td><td>Alex Tan</td><td>Add section</td></tr>"
                "<tr><td><strong>v1.0.0</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr>"
                "</tbody>",
            )
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path)
            self.assertEqual(report["status"], "PASS", msg=report["errors"])
            self.assertEqual(report["version_history"], ["v1.10.0", "v1.2.0", "v1.0.0"])

    def test_version_history_ascending_order_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_2_0.html"
            doc = make_valid_doc(version="v1_2_0").replace(
                "<tbody><tr><td><strong>v1_2_0</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr></tbody>",
                "<tbody>"
                "<tr><td><strong>v1.0.0</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr>"
                "<tr><td><strong>v1.2.0</strong></td><td>2026-10-24</td><td>Alex Tan</td><td>Second rev</td></tr>"
                "</tbody>",
            )
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("must be sorted descending" in e for e in report["errors"]))
            self.assertTrue(any("Top Version History row" in e for e in report["errors"]))

    def test_version_history_duplicate_and_out_of_order_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "DOC-TS-DEMO-2026-1023-01-v1_2_0.html"
            doc = make_valid_doc(version="v1_2_0").replace(
                "<tbody><tr><td><strong>v1_2_0</strong></td><td>2026-10-23</td><td>Alex Tan</td><td>Initial draft</td></tr></tbody>",
                "<tbody>"
                "<tr><td><strong>v1_2_0</strong></td><td>2026-10-25</td><td>Alex Tan</td><td>Latest</td></tr>"
                "<tr><td>v1_0_0</td><td>2026-10-23</td><td>Alex Tan</td><td>Initial</td></tr>"
                "<tr><td>v1_1_0</td><td>2026-10-24</td><td>Alex Tan</td><td>Middle out of order</td></tr>"
                "<tr><td>v1_1_0</td><td>2026-10-24</td><td>Alex Tan</td><td>Duplicate</td></tr>"
                "</tbody>",
            )
            path.write_text(doc, encoding="utf-8")
            report = verify_doc.verify_document(path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("must be sorted descending" in e for e in report["errors"]))
            self.assertTrue(any("Duplicate version row" in e for e in report["errors"]))


class TestExtractProse(unittest.TestCase):
    def test_extracts_clean_prose_skips_code_frontmatter_and_signoff(self) -> None:
        doc = make_valid_doc(
            body_extra='<div class="callout"><p>Important note with <code>inline_fn()</code> and &mdash; dash.</p></div>'
        )
        text, blocks, words = extract_prose.extract_prose(doc)
        self.assertIn("system architecture & interfaces", text)
        self.assertIn("Important note with and — dash.", text)
        self.assertNotIn("inline_fn()", text)
        self.assertNotIn("DOC-TS-DEMO-2026-1023-01", text)
        self.assertNotIn("Solution Architect", text)
        self.assertGreater(blocks, 0)
        self.assertGreater(words, 10)


class TestPreparePrint(unittest.TestCase):
    def test_strip_heading_icons_handles_attributes_and_nested_svg_and_malformed(self) -> None:
        html_in = (
            '<h2 id="sec-1"><svg class="icon" viewBox="0 0 24 24"><svg><path/></svg></svg> Overview</h2>'
            '<h3 id="sub-1"><svg viewBox="0 0 24 24" class="icon"><path/></svg> Sub</h3>'
        )
        cleaned = prepare_print.strip_heading_icons(html_in)
        self.assertEqual(cleaned, '<h2 id="sec-1">Overview</h2><h3 id="sub-1">Sub</h3>')
        # Malformed unclosed tag must terminate (no infinite loop)
        self.assertEqual(prepare_print.strip_icon_svgs('<svg class="icon" broken'), '<svg class="icon" broken')

    def test_prepare_print_light_and_dark_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            src = t / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            out_light = t / "DOC-TS-DEMO-2026-1023-01-v1_0_0_print.html"
            out_dark = t / "DOC-TS-DEMO-2026-1023-01-v1_0_0_dark_print.html"
            src.write_text(
                make_valid_doc(
                    style_extra="@media print { body { background: #fff; } }",
                    script_block="<script>console.log('hi');</script>",
                ),
                encoding="utf-8",
            )

            warnings_light = prepare_print.prepare_print_html(src, out_light, dark=False)
            self.assertEqual(warnings_light, [])
            light_html = out_light.read_text(encoding="utf-8")
            self.assertNotIn("<script>", light_html)
            self.assertNotIn('class="icon"', light_html)
            self.assertIn("DOC-TS-DEMO-2026-1023-01 · Version v1_0_0 · Demo Architecture Spec", light_html)
            self.assertNotIn("position: running", light_html)

            warnings_dark = prepare_print.prepare_print_html(src, out_dark, dark=True)
            self.assertEqual(warnings_dark, [])
            dark_html = out_dark.read_text(encoding="utf-8")
            self.assertNotIn("@media print", dark_html)
            self.assertIn("@page", dark_html)

    def test_warns_on_unrendered_mermaid_and_css_grid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            src = t / "DOC-TS-DEMO-2026-1023-01-v1_0_0.html"
            out = t / "out.html"
            src.write_text(
                make_valid_doc(
                    body_extra='<div class="mermaid-wrapper"><pre class="mermaid">graph TD; A-->B;</pre></div>',
                    style_extra=".grid { display: grid; gap: 1rem; }",
                ),
                encoding="utf-8",
            )
            warnings = prepare_print.prepare_print_html(src, out, dark=True)
            self.assertTrue(any("unrendered" in w for w in warnings))
            self.assertTrue(any("display: grid" in w for w in warnings))
            self.assertTrue(any("gap:" in w for w in warnings))


class TestCheckMermaidSizes(unittest.TestCase):
    def test_measure_js_contains_pass_fail_and_error_icon_check(self) -> None:
        self.assertIn("g.error-icon", check_mermaid_sizes.MEASURE_JS)
        self.assertIn("status:", check_mermaid_sizes.MEASURE_JS)
        self.assertIn("Math.min(vbWidth, wrapperWidth)", check_mermaid_sizes.MEASURE_JS)


if __name__ == "__main__":
    unittest.main()
