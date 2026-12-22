#!/usr/bin/env python3
"""Add the highest-numbered root issue file to the Gazette archive landing page."""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ISSUE_PATTERN = re.compile(r"issue-(\d{3})\.html\Z")
CAPTURE_CLASSES = {"kicker", "headline", "deck", "subhead", "byline"}
VOID_ELEMENTS = {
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


class IssueMetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.values: dict[str, list[str]] = {}
        self.stack: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        captures = [name for name in CAPTURE_CLASSES if name in classes]
        for name in captures:
            self.values.setdefault(name, [])
        if tag == "title":
            captures.append("title")
            self.values.setdefault("title", [])
        self.stack.append((tag, captures))
        if tag in VOID_ELEMENTS:
            self._close_tag(tag)

    def handle_endtag(self, tag: str) -> None:
        self._close_tag(tag)

    def _close_tag(self, tag: str) -> None:
        while self.stack:
            open_tag, captures = self.stack.pop()
            if open_tag == tag:
                break

    def handle_data(self, data: str) -> None:
        for _, captures in self.stack:
            for name in captures:
                self.values[name].append(data)


def text_for(values: dict[str, list[str]], name: str) -> str:
    return " ".join(" ".join(values.get(name, [])).split())


def metadata_for(issue_path: Path, number: int) -> dict[str, str]:
    parser = IssueMetadataParser()
    parser.feed(issue_path.read_text(encoding="utf-8"))
    title = text_for(parser.values, "headline")
    deck = text_for(parser.values, "deck") or text_for(parser.values, "subhead")
    if not title or not deck:
        raise ValueError(f"{issue_path.name} must include a headline and deck/subhead")

    byline = text_for(parser.values, "byline")
    byline = re.sub(r"^By\s+", "", byline, flags=re.IGNORECASE)
    issue_title = text_for(parser.values, "title")
    date = issue_title.rsplit("|", 1)[-1].strip() if "|" in issue_title else ""

    return {
        "number": f"{number:03}",
        "href": issue_path.name,
        "kicker": text_for(parser.values, "kicker") or "The Craig Gazette",
        "headline": title,
        "deck": deck,
        "byline": byline or "The Craig Gazette",
        "date": date or "Current Issue",
    }


def render_card(issue: dict[str, str]) -> str:
    def escaped(key: str) -> str:
        return html.escape(issue[key], quote=True)

    return f'''<a class="issue-card" href="{escaped("href")}">
  <div class="latest-badge">Latest</div>
  <div class="issue-number">{escaped("number")}<span>No.</span></div>
  <div class="issue-divider"></div>
  <div class="issue-content">
    <div class="issue-kicker">{escaped("kicker")}</div>
    <div class="issue-headline">{escaped("headline")}</div>
    <div class="issue-deck">{escaped("deck")}</div>
    <div class="issue-meta"><span>{escaped("byline")}</span><span>{escaped("date")}</span><span>Moffat County</span></div>
  </div>
</a>
'''


def update_index(index_path: Path, issue: dict[str, str]) -> bool:
    content = index_path.read_text(encoding="utf-8")
    content = re.sub(
        r'(?m)^[ \t]*<div class="latest-badge">Latest</div>[ \t]*(?:\r?\n|$)',
        "",
        content,
    )
    content = content.replace('<div class="latest-badge">Latest</div>', "")
    existing_card = re.compile(
        rf'<a class="issue-card" href="{re.escape(issue["href"])}">.*?</a>',
        re.DOTALL,
    )
    content = existing_card.sub("", content)

    issue_list = re.search(r'(<div class="issue-list">)\s*', content)
    if issue_list is None:
        raise ValueError(f"{index_path} does not contain the issue-list element")
    content = (
        content[: issue_list.start()]
        + issue_list.group(1)
        + "\n"
        + render_card(issue)
        + "\n"
        + content[issue_list.end() :]
    )

    original = index_path.read_text(encoding="utf-8")
    if content == original:
        return False
    index_path.write_text(content, encoding="utf-8")
    return True


def main() -> None:
    issues = [
        (int(match.group(1)), path)
        for path in ROOT.iterdir()
        if (match := ISSUE_PATTERN.fullmatch(path.name))
    ]
    if not issues:
        raise ValueError("No root issue-NNN.html files found")

    number, path = max(issues, key=lambda item: item[0])
    issue = metadata_for(path, number)
    if update_index(ROOT / "index.html", issue):
        print(f"Updated index.html with Issue {issue['number']}: {issue['headline']}")
    else:
        print(f"index.html already lists Issue {issue['number']} as latest")


if __name__ == "__main__":
    main()
