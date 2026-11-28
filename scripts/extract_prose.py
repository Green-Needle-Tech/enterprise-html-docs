#!/usr/bin/env python3
"""Extract authored prose from an Enterprise HTML Document for sloptrim scoring.

Skips <script>, <style>, <code>, <pre>, <svg>, <header>, .doc-frontmatter,
and #approval-signoff / .signoff-table, cleanly decodes HTML entities, and
avoids duplicate extraction of nested elements.

Usage:
    python3 scripts/extract_prose.py doc.html -o /tmp/extracted_text.txt
    python3 scripts/extract_prose.py doc.html --stats
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SKIP_TAGS = frozenset({"script", "style", "code", "pre", "svg", "header"})
SKIP_CLASSES = frozenset({"doc-frontmatter", "signoff-table"})
SKIP_IDS = frozenset({"approval-signoff"})
PROSE_TAGS = frozenset({"p", "li", "td", "blockquote"})
CALLOUT_CLASSES = frozenset({"callout", "note"})


class ProseExtractor(HTMLParser):
    """HTMLParser that extracts clean prose paragraphs without tag/entity noise."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._block_stack: list[tuple[str, list[str]]] = []
        self.blocks: list[str] = []

    @staticmethod
    def _attr_map(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {k.lower(): (v or "") for k, v in attrs}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        am = self._attr_map(attrs)
        classes = set(am.get("class", "").split())
        elem_id = am.get("id", "")

        if self._skip_stack:
            # Track nested tags matching current skip sentinel if same tag name
            if tag_l == self._skip_stack[-1]:
                self._skip_stack.append(tag_l)
            return

        if (
            tag_l in SKIP_TAGS
            or bool(classes & SKIP_CLASSES)
            or elem_id in SKIP_IDS
        ):
            self._skip_stack.append(tag_l)
            return

        is_prose = tag_l in PROSE_TAGS or (tag_l == "div" and bool(classes & CALLOUT_CLASSES))
        if is_prose:
            self._block_stack.append((tag_l, []))

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._skip_stack:
            if tag_l == self._skip_stack[-1]:
                self._skip_stack.pop()
            return

        if self._block_stack and self._block_stack[-1][0] == tag_l:
            _, buf = self._block_stack.pop()
            text = re.sub(r"\s+", " ", "".join(buf)).strip()
            if text:
                self.blocks.append(text)

    def handle_data(self, data: str) -> None:
        if self._skip_stack or not self._block_stack:
            return
        # Append only to the innermost active prose block so nested <p> inside
        # <td> or .callout isn't double-counted.
        self._block_stack[-1][1].append(data)


def extract_prose(doc: str) -> tuple[str, int, int]:
    """Return (extracted_text, block_count, word_count)."""
    parser = ProseExtractor()
    parser.feed(doc)
    parser.close()
    text = "\n\n".join(parser.blocks)
    word_count = len(text.split())
    return text, len(parser.blocks), word_count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract clean authored prose from enterprise HTML for sloptrim."
    )
    parser.add_argument("html_path", type=Path, help="Input HTML file path")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output text file path")
    parser.add_argument("--stats", action="store_true", help="Print block/word counts to stdout")
    args = parser.parse_args(argv)

    if not args.html_path.is_file():
        print(f"ERROR: File not found: {args.html_path}", file=sys.stderr)
        return 1

    doc = args.html_path.read_text(encoding="utf-8")
    text, blocks, words = extract_prose(doc)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"Extracted {blocks} blocks ({words} words) -> {args.output}", file=sys.stderr)
    elif args.stats:
        print(f"blocks={blocks} words={words}")
    else:
        print(text)
        print(f"Extracted {blocks} blocks ({words} words)", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
