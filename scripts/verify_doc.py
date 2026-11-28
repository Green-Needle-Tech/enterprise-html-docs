#!/usr/bin/env python3
"""Batch compliance verification for Enterprise HTML Documents.

Runs tag-balance, self-contained render-dependency scan, 7-field frontmatter
validation, placeholder/forbidden-term scans, enterprise frame checks,
optional Markdown-conversion checks, and optional theme-remnant checks.

Usage:
    python3 scripts/verify_doc.py path/to/DOC-TS-PROJ-2026-1023-01-v1_0_0.html
    python3 scripts/verify_doc.py doc.html --from-markdown --expected-h2 8
    python3 scripts/verify_doc.py doc.html --theme-check light --json
"""

from __future__ import annotations

import argparse
import datetime as dt
import html as html_mod
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

DOC_ID_RE = re.compile(r"^DOC-[A-Z0-9]+-[A-Z0-9]+-\d{4}-\d{4}-\d{2}$")
VERSION_LINE_RE = re.compile(r"^Version\s+(v\d+_\d+_\d+)$")
SEMVER_RE = re.compile(r"\bv?(\d+)[._](\d+)[._](\d+)\b", re.IGNORECASE)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FILENAME_RE = re.compile(r"^(DOC-[A-Z0-9]+-[A-Z0-9]+-\d{4}-\d{4}-\d{2})-(v\d+_\d+_\d+)(?:_print)?\.html$")

DARK_THEME_HEX = ("#0D1117", "#161B22", "#1C2129", "#E6EDF3", "#8B949E", "#30363D", "#FF7B72")
LIGHT_THEME_HEX = ("#37352F", "#F7F7F5", "#F1F1EF", "#EDECE9", "#EB5757")

EXPECTED_SIGNOFF_HEADERS = ["role", "name", "signature", "remarks", "date"]
UNRESOLVED_AUTHOR_TOKENS = ("author_name", "{{author}}", "tbd", "todo", "placeholder", "[name]", "xxx")


def parse_semver(text: str) -> tuple[int, int, int] | None:
    """Extract numeric (major, minor, patch) SemVer tuple from strings like v1_2_0 or v1.2.0."""
    m = SEMVER_RE.search(text)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


class TagBalanceParser(HTMLParser):
    """HTMLParser that tracks tag nesting while properly ignoring HTML5 void elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: list[tuple[str, int, int]] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in VOID_ELEMENTS:
            return
        line, col = self.getpos()
        self.stack.append((tag_l, line, col))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Self-closing tag (e.g. <path .../>, <img .../>) — balanced by definition.
        return

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in VOID_ELEMENTS:
            return
        line, col = self.getpos()
        if not self.stack:
            self.errors.append(f"Line {line}:{col}: unmatched closing </{tag_l}> (stack empty)")
            return
        top_tag, top_line, top_col = self.stack[-1]
        if top_tag == tag_l:
            self.stack.pop()
            return
        # Check if an ancestor matches (indicates unclosed inner tag, e.g. unescaped <prompt>).
        for idx in range(len(self.stack) - 2, -1, -1):
            if self.stack[idx][0] == tag_l:
                unclosed = ", ".join(
                    f"<{t}> (line {ln})" for t, ln, _ in self.stack[idx + 1 :]
                )
                self.errors.append(
                    f"Line {line}:{col}: </{tag_l}> closed before unclosed inner tag(s): {unclosed}"
                )
                del self.stack[idx:]
                return
        self.errors.append(
            f"Line {line}:{col}: mismatched </{tag_l}> (expected </{top_tag}> opened at line {top_line}:{top_col})"
        )

    def finalize(self) -> list[str]:
        for tag, line, col in reversed(self.stack):
            self.errors.append(f"Line {line}:{col}: unclosed <{tag}>")
        return self.errors


class StructureExtractor(HTMLParser):
    """Extract structural metadata (title, h1, h2, frontmatter, signoff, version history, header nesting)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: list[str] = []

        self.in_header_depth = 0
        self.h1_in_header = False

        self.in_h1 = False
        self.h1_buf: list[str] = []
        self.h1_list: list[str] = []

        self.in_h2 = False
        self.h2_buf: list[str] = []
        self.h2_list: list[str] = []

        self.frontmatter_found = False
        self.deprecated_meta_classes: list[str] = []
        self._fm_depth = 0
        self._fm_child_depth = 0
        self._fm_buf: list[str] = []
        self.frontmatter_fields: list[str] = []
        self.fm_title_class_text: str | None = None
        self._in_fm_title_class = False
        self._fm_title_buf: list[str] = []

        self.signoff_section_found = False
        self.signoff_table_found = False
        self._in_signoff_table = False
        self._signoff_table_depth = 0
        self._in_thead = False
        self._in_tbody = False
        self._in_cell_tag: str | None = None
        self._cell_buf: list[str] = []
        self._current_row: list[str] = []
        self.signoff_headers: list[str] = []
        self.signoff_rows: list[list[str]] = []

        self._awaiting_vh_table = False
        self.version_history_table_found = False
        self._in_vh_table = False
        self._vh_table_depth = 0
        self._vh_in_thead = False
        self._vh_in_tbody = False
        self._vh_cell_tag: str | None = None
        self._vh_cell_buf: list[str] = []
        self._vh_current_row: list[str] = []
        self.version_history_headers: list[str] = []
        self.version_history_rows: list[list[str]] = []

        self.logo_imgs: list[dict[str, str]] = []
        self._skip_text_depth = 0

    @staticmethod
    def _attr_map(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {k.lower(): (v or "") for k, v in attrs}

    @staticmethod
    def _classes(attr_map: dict[str, str]) -> set[str]:
        return set(attr_map.get("class", "").split())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        am = self._attr_map(attrs)
        cls = self._classes(am)

        if tag_l in ("script", "style", "svg"):
            self._skip_text_depth += 1
            return

        if tag_l == "title":
            self.in_title = True

        if tag_l == "header":
            self.in_header_depth += 1

        if tag_l == "h1":
            self.in_h1 = True
            self.h1_buf = []
            if self.in_header_depth > 0:
                self.h1_in_header = True

        if tag_l == "h2":
            self.in_h2 = True
            self.h2_buf = []
            self._awaiting_vh_table = False

        if tag_l == "img":
            if "gnt-logo" in cls or am.get("src", "").startswith("data:image/svg+xml;base64,"):
                self.logo_imgs.append(am)

        if tag_l == "div":
            if "doc-frontmatter" in cls and self._fm_depth == 0:
                self.frontmatter_found = True
                self._fm_depth = 1
            elif self._fm_depth > 0:
                self._fm_depth += 1
                if self._fm_depth == 2:
                    self._fm_child_depth = 1
                    self._fm_buf = []
                    if "fm-title" in cls:
                        self._in_fm_title_class = True
                        self._fm_title_buf = []
            elif self.in_header_depth > 0 and cls.intersection({"meta", "doc-meta", "meta-block"}):
                self.deprecated_meta_classes.extend(sorted(cls.intersection({"meta", "doc-meta", "meta-block"})))

        if tag_l == "section" and am.get("id") == "approval-signoff":
            self.signoff_section_found = True

        if tag_l == "table":
            if "signoff-table" in cls and not self._in_signoff_table:
                self.signoff_table_found = True
                self._in_signoff_table = True
                self._signoff_table_depth = 1
            elif self._in_signoff_table:
                self._signoff_table_depth += 1
            elif self._awaiting_vh_table and not self._in_vh_table:
                self.version_history_table_found = True
                self._in_vh_table = True
                self._vh_table_depth = 1
                self._awaiting_vh_table = False
            elif self._in_vh_table:
                self._vh_table_depth += 1

        if self._in_signoff_table:
            if tag_l == "thead":
                self._in_thead = True
            elif tag_l == "tbody":
                self._in_tbody = True
            elif tag_l == "tr":
                self._current_row = []
            elif tag_l in ("th", "td"):
                self._in_cell_tag = tag_l
                self._cell_buf = []

        if self._in_vh_table:
            if tag_l == "thead":
                self._vh_in_thead = True
            elif tag_l == "tbody":
                self._vh_in_tbody = True
            elif tag_l == "tr":
                self._vh_current_row = []
            elif tag_l in ("th", "td"):
                self._vh_cell_tag = tag_l
                self._vh_cell_buf = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l == "img":
            am = self._attr_map(attrs)
            cls = self._classes(am)
            if "gnt-logo" in cls or am.get("src", "").startswith("data:image/svg+xml;base64,"):
                self.logo_imgs.append(am)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in ("script", "style", "svg"):
            if self._skip_text_depth > 0:
                self._skip_text_depth -= 1
            return

        if tag_l == "title":
            self.in_title = False
        elif tag_l == "header" and self.in_header_depth > 0:
            self.in_header_depth -= 1
        elif tag_l == "h1" and self.in_h1:
            self.h1_list.append(_norm_ws("".join(self.h1_buf)))
            self.in_h1 = False
        elif tag_l == "h2" and self.in_h2:
            h2_text = _norm_ws("".join(self.h2_buf))
            self.h2_list.append(h2_text)
            self.in_h2 = False
            h2_l = h2_text.lower()
            if not self.version_history_table_found and (
                "version history" in h2_l or "document history" in h2_l
            ):
                self._awaiting_vh_table = True

        if tag_l == "div" and self._fm_depth > 0:
            if self._fm_depth == 2:
                text = _norm_ws("".join(self._fm_buf))
                self.frontmatter_fields.append(text)
                if self._in_fm_title_class:
                    self.fm_title_class_text = _norm_ws("".join(self._fm_title_buf))
                    self._in_fm_title_class = False
            self._fm_depth -= 1

        if self._in_signoff_table:
            if tag_l in ("th", "td") and self._in_cell_tag == tag_l:
                self._current_row.append(_norm_ws("".join(self._cell_buf)))
                self._in_cell_tag = None
            elif tag_l == "tr":
                if self._in_thead and self._current_row:
                    self.signoff_headers = self._current_row
                elif self._in_tbody and self._current_row:
                    self.signoff_rows.append(self._current_row)
                elif not self._in_thead and not self._in_tbody and self._current_row:
                    if not self.signoff_headers:
                        self.signoff_headers = self._current_row
                    else:
                        self.signoff_rows.append(self._current_row)
            elif tag_l == "thead":
                self._in_thead = False
            elif tag_l == "tbody":
                self._in_tbody = False
            elif tag_l == "table":
                self._signoff_table_depth -= 1
                if self._signoff_table_depth == 0:
                    self._in_signoff_table = False

        if self._in_vh_table:
            if tag_l in ("th", "td") and self._vh_cell_tag == tag_l:
                self._vh_current_row.append(_norm_ws("".join(self._vh_cell_buf)))
                self._vh_cell_tag = None
            elif tag_l == "tr":
                if self._vh_in_thead and self._vh_current_row:
                    self.version_history_headers = self._vh_current_row
                elif self._vh_in_tbody and self._vh_current_row:
                    self.version_history_rows.append(self._vh_current_row)
                elif not self._vh_in_thead and not self._vh_in_tbody and self._vh_current_row:
                    if not self.version_history_headers:
                        self.version_history_headers = self._vh_current_row
                    else:
                        self.version_history_rows.append(self._vh_current_row)
            elif tag_l == "thead":
                self._vh_in_thead = False
            elif tag_l == "tbody":
                self._vh_in_tbody = False
            elif tag_l == "table":
                self._vh_table_depth -= 1
                if self._vh_table_depth == 0:
                    self._in_vh_table = False

    def handle_data(self, data: str) -> None:
        if self._skip_text_depth > 0:
            return
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.h1_buf.append(data)
        if self.in_h2:
            self.h2_buf.append(data)
        if self._fm_depth >= 2:
            self._fm_buf.append(data)
            if self._in_fm_title_class:
                self._fm_title_buf.append(data)
        if self._in_cell_tag is not None:
            self._cell_buf.append(data)
        if self._vh_cell_tag is not None:
            self._vh_cell_buf.append(data)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_scripts(doc: str) -> str:
    return re.sub(r"<script\b[^>]*>.*?</script>", "", doc, flags=re.IGNORECASE | re.DOTALL)


def strip_blocks(doc: str, tags: tuple[str, ...]) -> str:
    pattern = r"<(" + "|".join(tags) + r")\b[^>]*>.*?</\1>"
    return re.sub(pattern, "", doc, flags=re.IGNORECASE | re.DOTALL)


def strip_base64_uris(doc: str) -> str:
    return re.sub(r"data:[^;\"'\s]+;base64,[A-Za-z0-9+/=\s]+", "data:STRIPPED_BASE64", doc)


def verify_document(
    path: Path,
    *,
    from_markdown: bool = False,
    theme_check: str | None = None,
    expected_h2: int | None = None,
) -> dict[str, object]:
    """Run the full enterprise HTML compliance suite and return a structured report."""
    doc = path.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Tag balance
    tb = TagBalanceParser()
    tb.feed(doc)
    tb.close()
    tag_errors = tb.finalize()
    for err in tag_errors:
        errors.append(f"[tag-balance] {err}")

    # Parse structure
    struct = StructureExtractor()
    struct.feed(doc)
    struct.close()

    doc_no_scripts = strip_scripts(doc)

    # 2. Self-contained render-dependency check
    dep_patterns = [
        (r"<link\b", "external <link> tag"),
        (r"<script\b[^>]*\bsrc\s*=", "external <script src=...>"),
        (r"@import\b", "CSS @import"),
        (r"fonts\.googleapis\.com", "Google Fonts URL"),
        (r"fonts\.gstatic\.com", "Google Fonts static URL"),
        (r"<iframe\b", "<iframe> element"),
        (r"<object\b", "<object> element"),
        (r"<embed\b", "<embed> element"),
        (r"<img\b[^>]*\bsrc\s*=\s*[\"']https?://", "external <img src='http...'>"),
    ]
    for pat, label in dep_patterns:
        matches = re.findall(pat, doc_no_scripts, flags=re.IGNORECASE)
        if matches:
            errors.append(f"[self-contained] Found {len(matches)} violation(s): {label}")

    # 3. 7-field Frontmatter Header Block validation
    fm_doc_id = ""
    fm_title = ""
    fm_version = ""
    if not struct.frontmatter_found:
        hint = (
            f" (found deprecated header class: {', '.join(struct.deprecated_meta_classes)})"
            if struct.deprecated_meta_classes
            else ""
        )
        errors.append(f"[frontmatter] Missing <div class=\"doc-frontmatter\"> block{hint}")
    else:
        fields = struct.frontmatter_fields
        if len(fields) != 7:
            errors.append(
                f"[frontmatter] Expected exactly 7 fields in .doc-frontmatter, found {len(fields)}: {fields}"
            )
        else:
            fm_doc_id, fm_title, fm_version_line, fm_date, fm_proj, fm_status, fm_author = fields
            if not DOC_ID_RE.match(fm_doc_id):
                errors.append(
                    f"[frontmatter] Field 1 (Document ID) invalid format: {fm_doc_id!r} "
                    "(expected DOC-<TYPE>-<PROJECT>-YYYY-MMDD-NN)"
                )
            if not fm_title:
                errors.append("[frontmatter] Field 2 (Title) is empty")

            vm = VERSION_LINE_RE.match(fm_version_line)
            if not vm:
                errors.append(
                    f"[frontmatter] Field 3 (Version) invalid: {fm_version_line!r} "
                    "(expected 'Version v<maj>_<min>_<patch>')"
                )
            else:
                fm_version = vm.group(1)

            if not ISO_DATE_RE.match(fm_date):
                errors.append(f"[frontmatter] Field 4 (Date) invalid ISO format: {fm_date!r} (expected YYYY-MM-DD)")
            else:
                try:
                    dt.date.fromisoformat(fm_date)
                except ValueError:
                    errors.append(f"[frontmatter] Field 4 (Date) is not a valid calendar date: {fm_date!r}")

            if not re.match(r"^Project:\s+\S+", fm_proj):
                errors.append(f"[frontmatter] Field 5 (Project) invalid: {fm_proj!r} (expected 'Project: <code>')")

            if not re.match(r"^Status:\s+\S+", fm_status):
                errors.append(f"[frontmatter] Field 6 (Status) invalid: {fm_status!r} (expected 'Status: <lifecycle>')")
            elif "—" not in fm_status:
                warnings.append(
                    f"[frontmatter] Field 6 (Status) typically uses an em dash (e.g. 'Status: Draft — For Review'): {fm_status!r}"
                )

            author_m = re.match(r"^Prepared By:\s+(.+)$", fm_author)
            if not author_m or not author_m.group(1).strip():
                errors.append(
                    f"[frontmatter] Field 7 (Prepared By) missing or empty: {fm_author!r}"
                )
            else:
                author_val = author_m.group(1).strip().lower()
                if any(tok in author_val for tok in UNRESOLVED_AUTHOR_TOKENS):
                    errors.append(
                        f"[frontmatter] Field 7 (Prepared By) contains unresolved placeholder: {fm_author!r}"
                    )

            # Filename consistency check
            fn_m = FILENAME_RE.match(path.name)
            if fn_m:
                fn_doc_id, fn_ver = fn_m.group(1), fn_m.group(2)
                if fm_doc_id and fm_doc_id != fn_doc_id:
                    errors.append(
                        f"[filename] Frontmatter DOC ID ({fm_doc_id}) != filename DOC ID ({fn_doc_id})"
                    )
                if fm_version and fm_version != fn_ver:
                    errors.append(
                        f"[filename] Frontmatter version ({fm_version}) != filename version ({fn_ver})"
                    )
            else:
                warnings.append(
                    f"[filename] '{path.name}' does not match <DocumentID>-v<maj>_<min>_<patch>.html"
                )

    # 4. Placeholder & forbidden-string scan (strip scripts + base64 first!)
    scan_text = strip_base64_uris(doc_no_scripts)
    if re.search(r"iris-spm", scan_text, flags=re.IGNORECASE):
        errors.append("[forbidden] Found forbidden reference to 'Iris-SPM'")

    placeholder_checks = [
        (r"\bLOGO_B64\b", 0, "LOGO_B64"),
        (r"\bPLACEHOLDER_B64\b", 0, "PLACEHOLDER_B64"),
        (r"\bMERMAID_JS\b", 0, "MERMAID_JS"),
        (r"\bPLACEHOLDER\b", re.IGNORECASE, "PLACEHOLDER"),
        (r"\bTODO\b", 0, "TODO (case-sensitive; Jira 'TO DO' is allowed)"),
        (r"\bXXX\b", 0, "XXX"),
        (r"\bTBD\b", 0, "TBD"),
        (r"\bAUTHOR_NAME\b", 0, "AUTHOR_NAME"),
        (r"\{\{[a-zA-Z0-9_.-]+\}\}", 0, "{{template_var}}"),
    ]
    for pat, flags, label in placeholder_checks:
        hits = re.findall(pat, scan_text, flags=flags)
        if hits:
            errors.append(f"[placeholder] Found {len(hits)} leftover token(s): {label}")

    # 5. Enterprise frame checks
    if not struct.logo_imgs:
        errors.append("[logo] No base64-embedded GNT logo <img> found")
    else:
        has_b64_logo = any(
            img.get("src", "").startswith("data:image/svg+xml;base64,") for img in struct.logo_imgs
        )
        if not has_b64_logo:
            errors.append("[logo] GNT logo <img> does not use a base64 SVG data URI")

    if not struct.signoff_section_found:
        errors.append("[signoff] Missing <section id=\"approval-signoff\">")
    if not struct.signoff_table_found:
        errors.append("[signoff] Missing <table class=\"signoff-table\">")
    else:
        norm_headers = [h.lower() for h in struct.signoff_headers]
        if norm_headers != EXPECTED_SIGNOFF_HEADERS:
            errors.append(
                f"[signoff] Expected columns {EXPECTED_SIGNOFF_HEADERS}, got {norm_headers}"
            )
        if not struct.signoff_rows:
            errors.append("[signoff] Sign-off table has 0 approver rows (minimum 1 required)")
        for idx, row in enumerate(struct.signoff_rows, start=1):
            if len(row) != 5:
                errors.append(f"[signoff] Row {idx} has {len(row)} columns (expected 5): {row}")
            else:
                if not row[0]:
                    errors.append(f"[signoff] Row {idx} has empty Role cell")
                non_blank = [
                    EXPECTED_SIGNOFF_HEADERS[c] for c in range(1, 5) if row[c].strip()
                ]
                if non_blank:
                    errors.append(
                        f"[signoff] Row {idx} ({row[0]}) must leave {non_blank} blank for signing"
                    )

    h2_lower = [h.lower() for h in struct.h2_list]
    has_vh_h2 = any("version history" in h or "document history" in h for h in h2_lower)
    if not has_vh_h2:
        errors.append("[frame] Missing Version History <h2> section")
    else:
        if not struct.version_history_table_found:
            errors.append("[version-history] Missing <table> in Version History section")
        elif not struct.version_history_rows:
            errors.append("[version-history] Version History table has 0 rows")
        else:
            parsed_vh: list[tuple[tuple[int, int, int], str]] = []
            for idx, row in enumerate(struct.version_history_rows, start=1):
                raw_ver = row[0] if row else ""
                sv = parse_semver(raw_ver)
                if sv is None:
                    errors.append(
                        f"[version-history] Row {idx} version cell is not valid SemVer: {raw_ver!r}"
                    )
                else:
                    parsed_vh.append((sv, raw_ver))
            for i in range(len(parsed_vh) - 1):
                prev_sv, prev_raw = parsed_vh[i]
                curr_sv, curr_raw = parsed_vh[i + 1]
                if prev_sv == curr_sv:
                    errors.append(
                        f"[version-history] Duplicate version row in Version History: {prev_raw!r} and {curr_raw!r}"
                    )
                elif prev_sv < curr_sv:
                    errors.append(
                        f"[version-history] Version History table must be sorted descending (newest first): "
                        f"found {prev_raw!r} before {curr_raw!r}"
                    )
            if fm_version and parsed_vh:
                fm_sv = parse_semver(fm_version)
                if fm_sv is not None and parsed_vh[0][0] != fm_sv:
                    errors.append(
                        f"[version-history] Top Version History row ({parsed_vh[0][1]!r}) must match "
                        f"current frontmatter version ({fm_version!r}) when sorted descending"
                    )

    if not any("glossary" in h for h in h2_lower):
        warnings.append("[frame] No Glossary <h2> section found (required for enterprise specs, architecture, and converted docs)")

    if expected_h2 is not None and len(struct.h2_list) != expected_h2:
        errors.append(
            f"[sections] Expected {expected_h2} <h2> sections, found {len(struct.h2_list)}: {struct.h2_list}"
        )

    # Check title tag version presence
    title_text = _norm_ws("".join(struct.title_parts))
    if fm_version:
        dot_ver = fm_version.replace("_", ".")
        if fm_version not in title_text and dot_ver not in title_text:
            warnings.append(
                f"[version] <title> ({title_text!r}) does not include version ({fm_version} / {dot_ver})"
            )

    # 6. Markdown-conversion checks
    if from_markdown:
        if len(struct.h1_list) != 1:
            errors.append(
                f"[markdown] Single-title check failed: expected 1 <h1>, found {len(struct.h1_list)}: {struct.h1_list}"
            )
        else:
            expected_title = struct.fm_title_class_text or fm_title
            if expected_title and struct.h1_list[0] != expected_title:
                errors.append(
                    f"[markdown] <h1> ({struct.h1_list[0]!r}) does not match frontmatter title ({expected_title!r})"
                )
        if struct.h1_in_header:
            errors.append("[markdown] <h1> must sit OUTSIDE the <header> flex row")

        # Strip script/style/code/pre, then strip HTML tags to inspect visible text nodes
        md_clean = strip_blocks(doc, ("script", "style", "code", "pre", "svg"))
        text_only = html_mod.unescape(re.sub(r"<[^>]+>", "\n", md_clean))
        md_patterns = [
            (r"\*\*", "bold syntax '**'"),
            (r"`", "inline code backtick '`'"),
            (r"\]\(", "markdown link ']('"),
            (r"(?m)^\s*#{1,6}\s+\S", "markdown heading '# ...'"),
            (r"(?m)^\s*\|.*\|.*\|\s*$", "markdown pipe table row"),
        ]
        for pat, label in md_patterns:
            hits = re.findall(pat, text_only)
            if hits:
                errors.append(f"[markdown] Surviving {label} in visible text ({len(hits)} match(es))")

    # 7. Theme remnant check
    if theme_check == "light":
        for hx in DARK_THEME_HEX:
            if re.search(re.escape(hx), scan_text, flags=re.IGNORECASE):
                errors.append(f"[theme-remnant] Leftover dark-theme hex color {hx} in light-mode doc")
    elif theme_check == "dark":
        for hx in LIGHT_THEME_HEX:
            if re.search(re.escape(hx), scan_text, flags=re.IGNORECASE):
                errors.append(f"[theme-remnant] Leftover light-theme hex color {hx} in dark-mode doc")

    return {
        "file": str(path),
        "size_kb": round(path.stat().st_size / 1024, 1),
        "status": "PASS" if not errors else "FAIL",
        "h1_count": len(struct.h1_list),
        "h2_count": len(struct.h2_list),
        "h2_titles": struct.h2_list,
        "signoff_roles": [r[0] for r in struct.signoff_rows if r],
        "version_history": [r[0] for r in struct.version_history_rows if r],
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify enterprise HTML document compliance.")
    parser.add_argument("html_path", type=Path, help="Path to HTML file to verify")
    parser.add_argument(
        "--from-markdown",
        action="store_true",
        help="Also run Markdown-conversion checks (MD-remnant scan + single-H1 check)",
    )
    parser.add_argument(
        "--theme-check",
        choices=("light", "dark"),
        default=None,
        help="Check for leftover hex tokens from the opposite theme",
    )
    parser.add_argument(
        "--expected-h2",
        type=int,
        default=None,
        help="Assert exact number of <h2> sections",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args(argv)

    if not args.html_path.is_file():
        print(f"ERROR: File not found: {args.html_path}", file=sys.stderr)
        return 1

    report = verify_document(
        args.html_path,
        from_markdown=args.from_markdown,
        theme_check=args.theme_check,
        expected_h2=args.expected_h2,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"{report['status']}: {report['file']} ({report['size_kb']} KB) | "
            f"H1={report['h1_count']} H2={report['h2_count']} | "
            f"Sign-off roles={len(report['signoff_roles'])}"
        )
        if report["warnings"]:
            print(f"Warnings ({len(report['warnings'])}):")
            for w in report["warnings"]:
                print(f"  WARN: {w}")
        if report["errors"]:
            print(f"Errors ({len(report['errors'])}):")
            for e in report["errors"]:
                print(f"  FAIL: {e}")

    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
