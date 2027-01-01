"""The wiki: `docs/wiki/` rendered into the body of `/wiki`.

The wiki is a docs site folded into one static page. `docs/wiki/nav.json`
names the tabs, their groups and each group's pages; each page is a Markdown
file with a title and a one-line description in its frontmatter. This module
turns them into one `<main>` body: the tabs as a second bar under the site's
own, the current tab's groups down the left, the page in the middle with its
headings on the right.
Every page is in the HTML; a few lines of script show the one the hash names
(`/wiki#theory/cfr`), and with no script every page simply reads in order.

The Markdown is a small dialect, documented in `docs/wiki/README.md`, parsed
here with the standard library alone because the generator that calls this
needs nothing else. It is deliberately strict: an unknown `wiki:` link, a page
named in `nav.json` without a file, or an unclosed block fails the build
rather than shipping a dead link.

Ids are global across the page, so a page's id is its path
(`theory/cfr`) and a heading's is the page's id, two hyphens, and the
heading's slug (`theory/cfr--the-walk`). A `wiki:` link is rewritten to that
fragment.
"""

from __future__ import annotations

import html
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIKI = ROOT / "docs" / "wiki"
REPO = "https://github.com/AlecROndo/drawmaha-solver"
# A two-column table whose first head is one of these is a glossary, set as a definition list.
GLOSSARY_HEADS = ("Term", "Concept")
# A table of more columns than this is set tighter and runs a little past the text, where the page has room.
WIDE_COLUMNS = 8


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def png_size(file: Path) -> tuple[int, int]:
    """A PNG's width and height in pixels, from its header, so the page can keep an image's place before it loads."""
    head = file.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{file}: a wiki figure must be a PNG")
    return struct.unpack(">II", head[16:24])


def slug(text: str) -> str:
    """A heading's anchor: its plain text lower-cased, every other run one hyphen."""
    plain = re.sub(r"[`*_]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text))
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-") or "section"


@dataclass
class Page:
    """One wiki page: where it sits in the nav, its frontmatter and its Markdown."""

    path: str
    tab: str
    group: str
    title: str
    description: str
    body: str
    headings: list[tuple[int, str, str]] = field(default_factory=list)  # (level, text html, id)


# ------------------------------------------------------------------ loading


def load_nav() -> list[dict]:
    return json.loads((WIKI / "nav.json").read_text())["tabs"]


def parse_frontmatter(text: str, where: str) -> tuple[dict[str, str], str]:
    """Split `---` frontmatter of `key: value` lines from the body."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        raise ValueError(f"{where}: no frontmatter")
    meta = {}
    for line in m.group(1).splitlines():
        if line.strip():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip().strip('"')
    for key in ("title", "description"):
        if not meta.get(key):
            raise ValueError(f"{where}: frontmatter has no {key}")
    return meta, text[m.end():]


def load_pages() -> list[Page]:
    pages = []
    for tab in load_nav():
        for group in tab["groups"]:
            for path in group["pages"]:
                file = WIKI / f"{path}.md"
                if not file.exists():
                    raise FileNotFoundError(f"docs/wiki/nav.json names {path}, but {file.relative_to(ROOT)} does not exist")
                meta, body = parse_frontmatter(file.read_text(), str(file.relative_to(ROOT)))
                pages.append(Page(path, tab["tab"], group["group"], meta["title"], meta["description"], body))
    return pages


# ------------------------------------------------------------------- inline


class Renderer:
    """Markdown to HTML for one page, resolving links against every page."""

    def __init__(self, page: Page, known: dict[str, set[str]]) -> None:
        self.page = page
        self.known = known  # page path -> its heading slugs

    # links -------------------------------------------------------------

    def href(self, target: str) -> tuple[str, bool]:
        """The URL a link points at, and whether it leaves the site."""
        if target.startswith("wiki:"):
            path, _, anchor = target[5:].partition("#")
            if path not in self.known:
                raise ValueError(f"{self.page.path}: link to unknown wiki page {path!r}")
            if anchor:
                if anchor not in self.known[path]:
                    raise ValueError(f"{self.page.path}: link to {path}#{anchor}, a heading that page does not have")
                return f"#{path}--{anchor}", False
            return f"#{path}", False
        if target.startswith("#"):
            anchor = target[1:]
            if anchor not in self.known[self.page.path]:
                raise ValueError(f"{self.page.path}: link to #{anchor}, a heading this page does not have")
            return f"#{self.page.path}--{anchor}", False
        if target.startswith("repo:"):
            rel = target[5:]
            if ".." in Path(rel.split("#")[0]).parts or rel.startswith("/"):
                raise ValueError(f"{self.page.path}: repo link {rel!r} must be a path inside the repository")
            if not (ROOT / rel.split("#")[0]).exists():
                raise ValueError(f"{self.page.path}: repo link to {rel}, which does not exist")
            kind = "tree" if (ROOT / rel.split("#")[0]).is_dir() else "blob"
            return f"{REPO}/{kind}/main/{rel}", True
        if target.startswith("/") and not target.startswith("//"):
            return target, False
        if target == REPO or target.startswith(REPO + "/"):
            return target, True
        # The site's one outside destination is the repository (tests/test_cover_page.py).
        raise ValueError(f"{self.page.path}: link {target!r} is not wiki:, repo:, a route or the repository")

    def inline(self, text: str) -> str:
        """Code spans first (their contents are literal), then links, then emphasis."""
        codes: list[str] = []

        def stash_code(m: re.Match) -> str:
            codes.append(f"<code>{esc(m.group(1))}</code>")
            return f"\x00{len(codes) - 1}\x00"

        text = re.sub(r"`([^`]+)`", stash_code, text)

        anchors: list[str] = []

        def link(m: re.Match) -> str:
            label, target = m.group(1), m.group(2)
            url, outside = self.href(target)
            rel = ' rel="noopener"' if outside else ""
            anchors.append(f'<a href="{esc(url)}"{rel}>')
            return f"\x01{len(anchors) - 1}\x01{label}\x02"

        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
        # Escape all the text, labels included, then put back the tags built above:
        # a literal "<a ...>" written in prose is text, never markup.
        s = esc(text).replace("&#x27;", "'")
        s = re.sub(r"\x01(\d+)\x01", lambda m: anchors[int(m.group(1))], s).replace("\x02", "</a>")
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
        return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)

    # blocks ------------------------------------------------------------

    def render(self, text: str) -> str:
        lines = text.splitlines()
        return self.blocks(lines, 0, len(lines))

    def blocks(self, lines: list[str], i: int, end: int) -> str:
        out: list[str] = []
        para: list[str] = []

        def flush() -> None:
            if para:
                out.append(f"<p>{self.inline(' '.join(s.strip() for s in para))}</p>")
                para.clear()

        while i < end:
            line = lines[i]
            stripped = line.strip()
            if not stripped:
                flush()
                i += 1
            elif stripped.startswith("```"):
                flush()
                lang = stripped[3:].strip()
                j = i + 1
                while j < end and not lines[j].strip().startswith("```"):
                    j += 1
                if j >= end:
                    raise ValueError(f"{self.page.path}: unclosed code fence at line {i + 1}")
                body = lines[i + 1 : j]
                if lang == "eq":
                    rows = "".join(f'<div class="wk-eq-row">{self.inline(r.strip())}</div>' for r in body if r.strip())
                    out.append(f'<div class="wk-eq" role="math">{rows}</div>')
                else:
                    cls = f' class="lang-{esc(lang)}"' if lang else ""
                    out.append(f"<pre><code{cls}>{esc(chr(10).join(body))}</code></pre>")
                i = j + 1
            elif stripped.startswith(":::"):
                flush()
                i = self.directive(lines, i, end, out)
            elif m := re.match(r"(#{2,4})\s+(.*)", stripped):
                flush()
                level = len(m.group(1))
                hid = f"{self.page.path}--{slug(m.group(2))}"
                inner = self.inline(m.group(2))
                if level <= 3:
                    self.page.headings.append((level, inner, hid))
                out.append(f'<h{level} id="{esc(hid)}">{inner}</h{level}>')
                i += 1
            elif stripped.startswith("|") and i + 1 < end and re.match(r"\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
                flush()
                i = self.table(lines, i, end, out)
            elif re.match(r"\s*([-*]|\d+\.)\s+", line):
                flush()
                i = self.list_(lines, i, end, out)
            elif m := re.match(r"!\[([^\]]*)\]\(fig:([^)]+)\)", stripped):
                flush()
                rel = m.group(2)
                if not (ROOT / "figures" / rel).exists():
                    raise ValueError(f"{self.page.path}: figure figures/{rel} does not exist")
                alt = m.group(1)
                width, height = png_size(ROOT / "figures" / rel)
                out.append(
                    f'<figure class="wk-fig"><div class="wk-shot"><img src="/figures/{esc(rel)}" alt="{esc(alt)}" width="{width}" height="{height}" loading="lazy"></div>'
                    f"<figcaption>{self.inline(alt)}</figcaption></figure>"
                )
                i += 1
            else:
                para.append(line)
                i += 1
        flush()
        return "\n".join(out)

    def directive(self, lines: list[str], i: int, end: int, out: list[str]) -> int:
        head = lines[i].strip()[3:].strip()
        kind, _, arg = head.partition(" ")
        depth, j = 1, i + 1
        while j < end:
            s = lines[j].strip()
            if s == ":::":
                depth -= 1
                if depth == 0:
                    break
            elif s.startswith(":::") and len(s) > 3:
                depth += 1
            j += 1
        if j >= end:
            raise ValueError(f"{self.page.path}: unclosed :::{kind} at line {i + 1}")
        if kind in ("note", "info", "tip", "warning"):
            inner = self.blocks(lines, i + 1, j)
            label = {"note": "Note", "info": "Info", "tip": "Tip", "warning": "Warning"}[kind]
            out.append(f'<aside class="wk-call {kind}"><p class="wk-call-k">{label}</p>{inner}</aside>')
        elif kind == "details":
            inner = self.blocks(lines, i + 1, j)
            out.append(f'<details class="wk-det"><summary>{self.inline(arg or "Details")}</summary><div class="wk-det-body">{inner}</div></details>')
        elif kind == "cards":
            cards = []
            for raw in lines[i + 1 : j]:
                s = raw.strip()
                if not s:
                    continue
                m = re.match(r"[-*]\s+\[([^\]]+)\]\(([^)\s]+)\)\s*[—–-]?\s*(.*)", s)
                if not m:
                    raise ValueError(f"{self.page.path}: a :::cards line must be '- [Title](target) text', got {s!r}")
                url, outside = self.href(m.group(2))
                rel = ' rel="noopener"' if outside else ""
                cards.append(
                    f'<li><a class="wk-card" href="{esc(url)}"{rel}><b>{self.inline(m.group(1))}</b>'
                    f"<span>{self.inline(m.group(3))}</span></a></li>"
                )
            out.append(f'<ul class="wk-cards">{"".join(cards)}</ul>')
        else:
            raise ValueError(f"{self.page.path}: unknown block :::{kind}")
        return j + 1

    def table(self, lines: list[str], i: int, end: int, out: list[str]) -> int:
        """A pipe table as hairline rows, or as a definition list when it is a glossary."""
        def cells(row: str) -> list[str]:
            row = row.strip().strip("|")
            parts, cur, in_code = [], "", False
            for ch in row:
                if ch == "`":
                    in_code = not in_code
                if ch == "|" and not in_code:
                    parts.append(cur)
                    cur = ""
                else:
                    cur += ch
            parts.append(cur)
            return [p.strip() for p in parts]

        head = cells(lines[i])
        aligns = ["r" if c.strip().endswith(":") and not c.strip().startswith(":") else "" for c in cells(lines[i + 1])]
        j = i + 2
        rows = []
        while j < end and lines[j].strip().startswith("|"):
            rows.append(cells(lines[j]))
            j += 1

        if len(head) == 2 and head[0] in GLOSSARY_HEADS:
            terms = "".join(f"<dt>{self.inline(term)}</dt><dd>{self.inline(meaning)}</dd>" for term, meaning in rows)
            out.append(f'<dl class="wk-terms">{terms}</dl>')
            return j

        def cls(k: int, first: bool) -> str:
            names = [n for n in ("k" if first and k == 0 else "", aligns[k] if k < len(aligns) else "") if n]
            return f' class="{" ".join(names)}"' if names else ""

        th = "".join(f"<th{cls(k, False)}>{self.inline(c)}</th>" for k, c in enumerate(head))
        body = "".join(
            "<tr>" + "".join(f"<td{cls(k, True)}>{self.inline(c)}</td>" for k, c in enumerate(r)) + "</tr>" for r in rows
        )
        wide = " wide" if len(head) > WIDE_COLUMNS else ""
        out.append(f'<div class="wk-table{wide}"><table class="hair"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
        return j

    def list_(self, lines: list[str], i: int, end: int, out: list[str]) -> int:
        """A list and its nested lists, by indentation; continuation lines join their item."""
        base = len(lines[i]) - len(lines[i].lstrip())
        ordered = bool(re.match(r"\s*\d+\.", lines[i]))
        items: list[list[str]] = []
        width = 2
        j = i
        while j < end:
            line = lines[j]
            if not line.strip():
                # a blank line ends the list unless the next line continues it
                if j + 1 < end and re.match(r"\s*([-*]|\d+\.)\s+", lines[j + 1]) and len(lines[j + 1]) - len(lines[j + 1].lstrip()) >= base:
                    j += 1
                    continue
                break
            indent = len(line) - len(line.lstrip())
            m = re.match(r"\s*([-*]|\d+\.)\s+(.*)", line)
            if m and indent == base:
                width = m.start(2) - indent  # the marker and its space: 2 for "- ", 3 for "1. "
                if bool(re.match(r"\d+\.", m.group(1))) != ordered:
                    break  # a numbered list after a bulleted one is a new list
                items.append([m.group(2)])
            elif m is None and items and len(items[-1]) == 1 and indent > base and not line.strip().startswith("```"):
                items[-1][0] += " " + line.strip()  # a wrapped first line, indented
            elif indent > base and items:
                items[-1].append(line[base + width :] if len(line) > base + width else line.strip())
            elif m is None and items and indent >= base and len(items[-1]) == 1:
                items[-1][0] += " " + line.strip()  # a wrapped first line
            else:
                break
            j += 1
        tag = "ol" if ordered else "ul"
        rendered = []
        for item in items:
            first, rest = item[0], item[1:]
            inner = self.inline(first)
            if rest:
                nested_lines = rest
                inner += self.blocks(nested_lines, 0, len(nested_lines))
            rendered.append(f"<li>{inner}</li>")
        out.append(f"<{tag}>{''.join(rendered)}</{tag}>")
        return j


# ------------------------------------------------------------------- the page


def known_headings(pages: list[Page]) -> dict[str, set[str]]:
    """Every page's heading slugs, read before any page renders so links can be checked."""
    known = {}
    for p in pages:
        slugs: set[str] = set()
        fence = False
        for line in p.body.splitlines():
            if line.strip().startswith("```"):
                fence = not fence
            elif not fence and (m := re.match(r"\s*#{2,4}\s+(.*)", line)):
                s = slug(m.group(1))
                if s in slugs:
                    # two headings, one id: the second would be unreachable by link
                    raise ValueError(f"{p.path}: two headings share the anchor {s!r}; reword one")
                slugs.add(s)
        known[p.path] = slugs
    return known


CSS = """
/* The wiki: a second bar of tabs, then the tab's pages | the page | its headings. The frame is the research page's:
   a 212 px rail and a 32 px gap, inside the same side padding, which grows past 1856 px. */
:root { --edge: max(var(--gutter), calc((100vw - 1760px) / 2)); --rail: 212px; --tabs-h: 44px; }
html { scroll-padding-top: calc(var(--nav-h) + var(--tabs-h) + 24px); }
main.wrap { max-width: none; padding: 0 var(--edge); }
.wk-tabs { position: sticky; z-index: 4; top: calc(var(--nav-h) + 1px); display: flex; gap: 0 32px; min-height: var(--tabs-h); margin: 0 calc(-1 * var(--edge)); padding: 0 var(--edge); background: var(--paper); border-bottom: 1px solid var(--rule); }
.wk-tabs .view { justify-content: center; height: var(--tabs-h); padding: 0; border-bottom: 1px solid transparent; font-size: 13px; text-decoration: none; }
.wk-tabs .view.current { border-bottom-color: var(--ink); font-weight: 600; }
.wk-grid { display: grid; grid-template-columns: var(--rail) minmax(0, 640px) minmax(0, 1fr); gap: 32px; }
.wk-menu { display: none; }
.wk-sides { grid-column: 1; }
.wk-pages { grid-column: 2; grid-row: 1; min-width: 0; }
.wk-tocs { grid-column: 3; grid-row: 1; }
/* the field that finds a page, at the right end of the tabs, its results under it */
.wk-find { position: relative; margin-left: auto; align-self: center; }
html:not(.wk-js) .wk-find { display: none; }
.wk-find input { width: 240px; height: 30px; padding: 0 10px; border: 1px solid var(--rule-2); border-radius: var(--r-2); background: var(--paper); font: 400 13px/1 var(--sans); color: var(--ink); }
.wk-find input::placeholder { color: var(--ink-3); opacity: 1; }
.wk-find input:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
.wk-found { position: absolute; z-index: 6; top: calc(100% + 6px); right: 0; width: 420px; max-height: min(440px, 70vh); overflow-y: auto; padding: 6px 0; border: 1px solid var(--rule-2); border-radius: var(--r-2); background: var(--paper); }
.wk-found[hidden] { display: none; }
.wk-found a { display: block; padding: 8px 14px; color: var(--ink-3); font-size: 13px; line-height: 1.4; text-decoration: none; }
.wk-found a b { display: block; font-weight: 600; font-size: 15px; color: var(--ink); }
/* two lines of a page's description are enough to choose by */
.wk-found a span { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.wk-found a:hover, .wk-found a[aria-selected='true'] { background: var(--paper-2); }
.wk-found p { margin: 0; padding: 8px 14px; font-size: 13px; line-height: 1.45; color: var(--ink-2); }
/* both rails stop under the two bars */
.wk-grid .rail { top: calc(var(--nav-h) + var(--tabs-h)); max-height: calc(100vh - var(--nav-h) - var(--tabs-h)); padding: 48px 0 24px; }
.wk-group + .wk-group { margin-top: 18px; }
.wk-side .k { position: relative; }
.wk-group:has(a[aria-current]) .k { color: var(--ink); border-bottom-color: var(--ink); }
.wk-group:has(a[aria-current]) .k::before { content: ''; position: absolute; left: 0; top: 3px; width: 7px; height: 7px; border-radius: 50%; background: var(--ink); }
.wk-tocs { padding-left: 40px; }
/* under the contents, in the column's empty foot: one faint plane of the home figure (/drift.js draws it) */
.wk-tocs .drift-layer { width: 176px; height: 112px; margin: 44px 0 0 -8px; }
.wk-toc .k { padding: 0; border: 0; box-shadow: none; }
.wk-toc a { padding: 4px 0; }
.wk-toc li.l3 a { padding-left: 16px; }
.wk-toc a[aria-current='true']::before { content: none; }
.wk-page { min-width: 0; padding-top: 48px; }
.wk-page + .wk-page { margin-top: 72px; border-top: 1px solid var(--rule); }
.wk-page h1 { font-size: 56px; line-height: 1.02; letter-spacing: -0.045em; overflow-wrap: break-word; }
.wk-page .lede { max-width: 46ch; line-height: 1.55; }
.wk-body { margin-top: 32px; color: var(--ink-2); }
.wk-body > :first-child { margin-top: 0; }
.wk-body p, .wk-body ul, .wk-body ol { margin: 16px 0 0; }
.wk-body strong { font-weight: 600; color: var(--ink); }
.wk-body h2 { margin: 72px 0 0; font-size: 36px; line-height: 1.08; letter-spacing: -0.035em; text-wrap: balance; }
.wk-body h3 { margin: 48px 0 0; font-size: 24px; line-height: 1.15; letter-spacing: -0.025em; text-wrap: balance; }
.wk-body h4 { margin: 32px 0 0; font-size: 17px; line-height: 1.25; font-weight: 600; letter-spacing: -0.015em; color: var(--ink); }
.wk-body a { color: var(--accent); text-decoration: underline; text-decoration-color: var(--rule-2); text-underline-offset: 3px; transition: text-decoration-color 0.15s; }
.wk-body a:hover { text-decoration-color: var(--accent); }
/* lists: an 8 px rule for a bullet, a mono figure for a number */
.wk-body ul, .wk-body ol { padding: 0; list-style: none; }
.wk-body li { position: relative; padding: 6px 0 6px 24px; }
.wk-body ul > li::before { content: ''; position: absolute; left: 2px; top: 17px; width: 8px; height: 1px; background: var(--ink); }
.wk-body ol { counter-reset: wk; }
.wk-body ol > li { counter-increment: wk; }
.wk-body ol > li::before { content: counter(wk); position: absolute; left: 0; top: 6px; font: 400 13px/23px var(--mono); color: var(--ink); }
.wk-body ol > li:nth-child(n + 10) { padding-left: 28px; }
.wk-body li > ul, .wk-body li > ol { margin: 6px 0 0; }
/* a glossary: the term, then its meaning, on hairlines */
.wk-terms { display: grid; grid-template-columns: 180px minmax(0, 1fr); margin: 16px 0 0; }
.wk-terms dt, .wk-terms dd { margin: 0; padding: 12px 0; border-bottom: 1px solid var(--rule); }
.wk-terms dt { padding-right: 24px; font-weight: 600; color: var(--ink); }
.wk-table { margin: 24px 0 0; overflow-x: auto; background: linear-gradient(to left, var(--paper) 12px, transparent) right / 24px 100% no-repeat local, linear-gradient(to left, var(--rule), transparent) right / 12px 100% no-repeat; } /* the grey edge shows while columns wait past it */
.wk-table td.k { min-width: 120px; }
.wk-table td { line-height: 1.5; }
.wk-table td.r { font: 400 13px/1.6 var(--mono); color: var(--ink); white-space: nowrap; }
.wk-table th code { text-transform: none; letter-spacing: 0; }
.wk-table td.r strong { font-weight: 500; }
.wk-table th { vertical-align: bottom; }
.wk-table table.hair :is(th, td):first-child { padding-left: 0; text-align: left; }
.wk-table.wide td, .wk-table.wide th { padding-right: 8px; padding-left: 0; }
.wk-table.wide td.r, .wk-table.wide th.r { padding: 14px 0 14px 7px; font-size: 12px; }
.wk-table.wide th.r { padding-top: 0; padding-bottom: 10px; letter-spacing: 0; }
.wk-table.wide td.k { min-width: 96px; }
.wk-body pre { margin: 24px 0 0; padding: 16px; background: var(--paper-2); border-radius: var(--r-2); overflow-x: auto; font: 400 13px/1.6 var(--mono); }
.wk-body pre code { background: none; padding: 0; font-size: inherit; overflow-wrap: normal; }
.wk-eq { margin: 24px 0 0; padding: 0 0 0 16px; border-left: 1px solid var(--ink); font: 400 15px/1.9 var(--mono); color: var(--ink); overflow-x: auto; }
.wk-call { margin: 32px 0 0; padding: 14px 16px 16px; max-width: none; background: var(--paper-2); border-top: 1px solid var(--ink); font-size: 15px; line-height: 1.55; color: var(--ink-2); }
.wk-call.info, .wk-call.tip { border-top-color: var(--accent); }
.wk-call.warning { border-top-color: var(--act-bet); }
.wk-call > p.wk-call-k { margin: 0; font: var(--t-label); letter-spacing: var(--track-label); text-transform: uppercase; color: var(--ink-3); }
.wk-call > :nth-child(2) { margin-top: 8px; }
.wk-call code { background: var(--paper); }
.wk-det { margin: 32px 0 0; border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule); }
.wk-det + .wk-det { margin-top: 0; border-top: 0; }
.wk-det summary { cursor: pointer; padding: 12px 0; font-weight: 600; color: var(--ink); transition: color 0.15s; }
.wk-det summary:hover { color: var(--accent); }
.wk-det-body { padding-bottom: 24px; }
.wk-det-body > :first-child { margin-top: 0; }
.wk-fig { margin: 32px 0 0; border-top: 1px solid var(--rule); padding-top: 16px; }
.wk-fig img { display: block; max-width: 100%; height: auto; }
.wk-fig figcaption { margin-top: 12px; font-size: 13px; line-height: 1.5; color: var(--ink-3); }
/* what to read next: a plain list of links, each with its line */
.wk-body .wk-cards { margin-top: 48px; }
.wk-card, .wk-body a.wk-card { display: block; color: var(--ink-2); text-decoration: none; transition: transform var(--t-press) var(--ease-out); }
.wk-card b { margin-right: 10px; font-weight: 600; color: var(--accent); }
.wk-card:hover b { text-decoration: underline; text-underline-offset: 3px; }
.wk-card:active { transform: translateY(1px); }
.wk-pager { display: grid; grid-template-columns: 1fr 1fr; gap: 32px; margin-top: 72px; padding-top: 16px; border-top: 1px solid var(--ink); }
.wk-pager a { display: block; text-decoration: none; color: var(--ink); transition: color 0.15s, transform var(--t-press) var(--ease-out); }
.wk-pager a:hover { color: var(--accent); }
.wk-pager a:active { transform: translateY(1px); }
.wk-pager a span { display: block; padding-top: 12px; font: var(--t-label); color: var(--ink-3); letter-spacing: var(--track-label); text-transform: uppercase; }
.wk-pager a b { display: block; margin-top: 6px; font-weight: 600; font-size: 24px; line-height: 1.15; letter-spacing: -0.025em; text-wrap: balance; }
.wk-pager a.next { text-align: right; grid-column: 2; }
footer .wrap { max-width: none; padding: 0 var(--edge) 0 calc(var(--edge) + var(--rail) + 32px); }
/* With the script, only the current tab's groups, the current page and its headings show. Without it all of them do, in order. */
.wk-js .wk-side[hidden], .wk-js .wk-page[hidden], .wk-js .wk-toc[hidden] { display: none; }
.wk-js .wk-page + .wk-page { margin-top: 0; border-top: 0; }
.wk-js .wk-page { scroll-margin-top: 100vh; } /* the browser's own jump to a page's id is the top of the window */
html:not(.wk-js) .wk-grid .rail { position: static; max-height: none; }
@media (min-width: 1200px) {
  .wk-table.wide { margin-right: -40px; }
}
@media (max-width: 1199px) {
  .wk-grid { grid-template-columns: var(--rail) minmax(0, 1fr); }
  .wk-page { max-width: 640px; }
  .wk-tocs { display: none; }
}
/* One column: the tab's pages fold under a button above the page. */
@media (max-width: 1024px) {
  .wk-grid { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .wk-grid .rail { max-height: none; padding: 24px 0; border-bottom: 1px solid var(--rule); }
  .wk-js .wk-menu:not([hidden]) { display: flex; justify-content: space-between; align-items: center; width: 100%; min-height: 44px; border-bottom: 1px solid var(--rule); font-size: 13px; color: var(--ink); transition: transform var(--t-press) var(--ease-out); }
  .wk-menu:active { transform: translateY(1px); }
  .wk-menu::after { content: '+'; font: 400 17px/1 var(--mono); }
  .wk-menu[aria-expanded='true']::after { content: '\\2212'; }
  .wk-js .wk-menu[aria-expanded='false'] + :is(.wk-sides, .wk-tocs) { display: none; }
  .wk-grid > * { grid-column: 1; grid-row: auto; }
  /* the page's own headings fold under a second button, above the page */
  .wk-js .wk-tocs { display: block; padding: 0; }
  .wk-tocs .drift-layer, .wk-toc .k { display: none; }
  .wk-side a, .wk-toc a { padding-top: 10px; padding-bottom: 10px; }
  .wk-side a[aria-current='true']::before { top: 16px; }
  .wk-page { padding-top: 32px; }
  .wk-tabs { gap: 0 24px; }
  .wk-find input { width: 176px; }
  footer .wrap { padding-left: var(--edge); }
}
@media (max-width: 768px) {
  html { scroll-padding-top: 24px; }
  .wk-tabs { position: static; flex-wrap: wrap; gap: 0 24px; }
  .wk-find { flex: 1 0 100%; padding: 4px 0 14px; }
  .wk-find input { width: 100%; height: 44px; font-size: 16px; } /* under 16 px a phone zooms the page when the field takes focus */
  .wk-found { top: calc(100% - 8px); left: 0; width: auto; }
  /* a figure keeps a width its labels can be read at, and scrolls in its frame like a wide table */
  .wk-shot { overflow-x: auto; background: linear-gradient(to left, var(--paper) 12px, transparent) right / 24px 100% no-repeat local, linear-gradient(to left, var(--rule), transparent) right / 12px 100% no-repeat; }
  .wk-shot img { width: 640px; max-width: none; mix-blend-mode: multiply; }
  .wk-table.wide td.k, .wk-table.wide th:first-child { position: sticky; left: 0; background: var(--paper); box-shadow: 1px 0 0 0 var(--rule); }
  .wk-page h1 { font-size: 34px; line-height: 1.04; }
  .wk-body h2 { margin-top: 56px; font-size: 28px; line-height: 1.1; }
  .wk-body h3 { font-size: 20px; line-height: 1.2; }
  .wk-terms { grid-template-columns: minmax(0, 1fr); }
  .wk-terms dt { padding-bottom: 0; border-bottom: 0; }
  .wk-terms dd { padding-top: 4px; }
  .wk-pager { gap: 20px; }
  .wk-pager a b { font-size: 17px; }
}
@media (prefers-reduced-motion: reduce) {
  .wk-card:active, .wk-pager a:active, .wk-menu:active { transform: none; }
}
"""

SCRIPT = """<script>
(function () {
  var root = document.documentElement;
  root.classList.add('wk-js');
  var all = function (selector, within) { return Array.prototype.slice.call((within || document).querySelectorAll(selector)); };
  var pages = all('.wk-page');
  var menus = all('.wk-menu'), menu = menus[0], contents = menus[1];
  var first = pages[0].id;
  var shown = null;

  // Mark one link of a list as the current one, and bring it into view if its rail scrolls.
  function mark(links, current) {
    links.forEach(function (a) {
      if (a === current) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    });
    var rail = current && current.closest('.rail');
    if (!rail) return;
    var a = current.getBoundingClientRect(), r = rail.getBoundingClientRect();
    if (a.top < r.top + 48) rail.scrollTop -= r.top + 48 - a.top;
    else if (a.bottom > r.bottom - 24) rail.scrollTop += a.bottom - r.bottom + 24;
  }

  // Show the page the hash names, and go to its heading when the hash names one.
  function show() {
    var target;
    try { target = decodeURIComponent(location.hash.slice(1)) || first; } catch (e) { target = first; }
    var id = target.split('--')[0];
    var page = document.getElementById(id);
    if (!page || !page.classList.contains('wk-page')) { id = first; page = document.getElementById(first); }
    var tab = page.getAttribute('data-tab');
    pages.forEach(function (p) { p.hidden = p !== page; });
    all('.wk-side').forEach(function (s) { s.hidden = s.getAttribute('data-tab') !== tab; });
    all('.wk-toc').forEach(function (t) { t.hidden = t.getAttribute('data-page') !== id; });
    all('.wk-tab').forEach(function (t) {
      var here = t.getAttribute('data-tab') === tab;
      t.classList.toggle('current', here);
      if (here) t.setAttribute('aria-current', 'true'); else t.removeAttribute('aria-current');
    });
    menu.textContent = 'Pages in ' + tab;
    menus.forEach(function (m) { m.setAttribute('aria-expanded', 'false'); });
    contents.hidden = !document.querySelector('.wk-toc:not([hidden])');
    mark(all('.wk-side a'), document.querySelector('.wk-side a[href="#' + id + '"]'));
    document.title = page.getAttribute('data-title') + ' \\u00b7 Drawmaha wiki';
    // Another page is at its place at once; a heading on this one is scrolled to.
    var behavior = page === shown ? 'auto' : 'instant';
    shown = page;
    var heading = target !== id ? document.getElementById(target) : null;
    if (heading) heading.scrollIntoView({ behavior: behavior }); else window.scrollTo({ top: 0, behavior: behavior });
    spy();
  }

  // The heading being read: the last one above the line an anchor stops at. At the foot of the page, where a short
  // last section cannot reach that line, it is the one the hash names if that is on screen, or else the last on screen.
  function spy() {
    var toc = document.querySelector('.wk-toc:not([hidden])');
    if (!toc || !toc.offsetParent) return;
    var links = all('a', toc);
    var line = parseFloat(getComputedStyle(root).scrollPaddingTop) + 8;
    var foot = window.innerHeight + window.scrollY >= root.scrollHeight - 2;
    var current = links[0];
    var named = null;
    links.forEach(function (a) {
      var id = a.getAttribute('href').slice(1);
      var top = document.getElementById(id).getBoundingClientRect().top;
      if (top < (foot ? window.innerHeight : line)) current = a;
      if (foot && '#' + id === decodeURIComponent(location.hash) && top >= 0 && top < window.innerHeight) named = a;
    });
    mark(links, named || current);
  }

  menus.forEach(function (m) {
    m.addEventListener('click', function () {
      m.setAttribute('aria-expanded', String(m.getAttribute('aria-expanded') !== 'true'));
      spy();
    });
  });
  // A heading picked on a phone folds the list away first, so the jump lands where the heading then is.
  document.querySelector('.wk-tocs').addEventListener('click', function (e) {
    if (!e.target.closest('a') || contents.getAttribute('aria-expanded') !== 'true') return;
    contents.setAttribute('aria-expanded', 'false');
    if (e.target.closest('a').hash === location.hash) show();
  });

  // Find a page: every word typed has to be in a page's title, description or tab, or in one of its headings.
  var field = document.querySelector('.wk-find input'), found = document.querySelector('.wk-found'), picked = -1;
  var entries = [];
  pages.forEach(function (p) {
    var title = p.getAttribute('data-title'), about = p.querySelector('.lede').textContent, tab = p.getAttribute('data-tab');
    entries.push({ to: p.id, title: title, note: tab + ': ' + about, text: (title + ' ' + about + ' ' + tab).toLowerCase(), rank: 1 });
    all('h2, h3', p).forEach(function (h) {
      entries.push({ to: h.id, title: h.textContent, note: 'In ' + title + ', ' + tab, text: (h.textContent + ' ' + title).toLowerCase(), rank: 3 });
    });
  });

  // The best eight entries for what is typed: a title that starts with it first, then pages, then headings.
  function matches(typed) {
    var words = typed.split(/\\s+/);
    var score = function (e) { var at = e.title.toLowerCase().indexOf(typed); return e.rank - (at === 0 ? 1 : at > 0 ? 0.5 : 0); };
    return entries.filter(function (e) { return words.every(function (w) { return e.text.indexOf(w) >= 0; }); })
      .sort(function (a, b) { return score(a) - score(b); }).slice(0, 8);
  }

  // Mark one result as the one Enter opens.
  function pick(i) {
    var links = all('a', found);
    picked = links.length ? (i + links.length) % links.length : -1;
    links.forEach(function (a, k) { a.setAttribute('aria-selected', String(k === picked)); });
    if (picked < 0) { field.removeAttribute('aria-activedescendant'); return; }
    field.setAttribute('aria-activedescendant', links[picked].id);
    var a = links[picked];
    if (a.offsetTop < found.scrollTop) found.scrollTop = a.offsetTop;
    else if (a.offsetTop + a.offsetHeight > found.scrollTop + found.clientHeight) found.scrollTop = a.offsetTop + a.offsetHeight - found.clientHeight;
  }

  // Put the results away.
  function close() {
    found.hidden = true;
    field.setAttribute('aria-expanded', 'false');
    field.removeAttribute('aria-activedescendant');
  }

  // List the results under the field as the reader types.
  function search() {
    var typed = field.value.trim().toLowerCase();
    if (!typed) { close(); return; }
    found.textContent = '';
    var hits = matches(typed);
    hits.forEach(function (e, k) {
      var a = document.createElement('a'), b = document.createElement('b'), note = document.createElement('span');
      a.href = '#' + e.to; a.id = 'wk-hit-' + k; a.tabIndex = -1; a.setAttribute('role', 'option');
      b.textContent = e.title;
      note.textContent = e.note;
      a.appendChild(b); a.appendChild(note);
      found.appendChild(a);
    });
    if (!hits.length) {
      var none = document.createElement('p');
      none.textContent = 'No title or heading matches \u201c' + field.value.trim() + '\u201d. Try one word, such as regret.';
      found.appendChild(none);
    }
    found.hidden = false;
    field.setAttribute('aria-expanded', 'true');
    pick(0);
  }

  field.addEventListener('input', search);
  field.addEventListener('focus', search);
  field.addEventListener('blur', close);
  field.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { close(); return; }
    if (found.hidden || picked < 0) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); pick(picked + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); pick(picked - 1); }
    else if (e.key === 'Enter') { e.preventDefault(); all('a', found)[picked].click(); }
  });
  found.addEventListener('mousedown', function (e) { e.preventDefault(); }); // the field keeps the focus until the click lands
  found.addEventListener('click', function (e) {
    var a = e.target.closest('a');
    if (!a) return;
    if (a.hash === location.hash) show(); // the same address again: go back to it
    field.value = '';
    field.blur();
  });
  window.addEventListener('hashchange', show);
  window.addEventListener('scroll', spy, { passive: true });
  window.addEventListener('resize', spy);
  show();
})();
</script>"""


def render() -> tuple[str, str, str, str]:
    """The wiki's body, its page CSS, its script, and the sources it was written from."""
    pages = load_pages()
    known = known_headings(pages)
    bodies = {p.path: Renderer(p, known).render(p.body) for p in pages}
    tabs = load_nav()

    first_of = {tab["tab"]: tab["groups"][0]["pages"][0] for tab in tabs}
    tab_links = "\n".join(
        f'    <a class="view wk-tab" data-tab="{esc(t["tab"])}" href="#{esc(first_of[t["tab"]])}">{esc(t["tab"])}</a>'
        for t in tabs
    )
    by_path = {p.path: p for p in pages}

    sides = []
    for t in tabs:
        groups = []
        for g in t["groups"]:
            items = "".join(
                f'<li><a href="#{esc(path)}" title="{esc(by_path[path].description)}">{esc(by_path[path].title)}</a></li>'
                for path in g["pages"]
            )
            groups.append(f'<div class="wk-group"><p class="k">{esc(g["group"])}</p><ul>{items}</ul></div>')
        sides.append(f'<nav class="rail wk-side" data-tab="{esc(t["tab"])}" aria-label="{esc(t["tab"])} pages">{"".join(groups)}</nav>')

    articles, tocs = [], []
    for k, p in enumerate(pages):
        prev = pages[k - 1] if k > 0 else None
        nxt = pages[k + 1] if k + 1 < len(pages) else None
        pager = ""
        if prev or nxt:
            left = f'<a class="prev" href="#{esc(prev.path)}"><span>Previous</span><b>← {esc(prev.title)}</b></a>' if prev else ""
            right = f'<a class="next" href="#{esc(nxt.path)}"><span>Next</span><b>{esc(nxt.title)} →</b></a>' if nxt else ""
            pager = f'<nav class="wk-pager" aria-label="Previous and next page">{left}{right}</nav>'
        articles.append(
            f'<article class="wk-page" id="{esc(p.path)}" data-tab="{esc(p.tab)}" data-title="{esc(p.title)}">\n'
            f'<header><h1>{esc(p.title)}</h1>'
            f'<p class="lede">{esc(p.description)}</p></header>\n'
            f'<div class="wk-body">\n{bodies[p.path]}\n</div>\n{pager}\n</article>'
        )
        if p.headings:
            items = "".join(
                f'<li class="l{level}"><a href="#{esc(hid)}">{re.sub(r"<[^>]+>", "", text)}</a></li>'
                for level, text, hid in p.headings
            )
            tocs.append(f'<nav class="rail wk-toc" data-page="{esc(p.path)}" aria-label="On this page"><p class="k">On this page</p><ul>{items}</ul></nav>')

    body = f"""<nav class="wk-tabs" aria-label="Wiki sections">
{tab_links}
    <div class="wk-find" role="search"><input type="text" role="combobox" placeholder="Find a page" aria-label="Find a page" aria-expanded="false" aria-controls="wk-found" aria-autocomplete="list" autocomplete="off" spellcheck="false" enterkeyhint="go"><div class="wk-found" id="wk-found" role="listbox" aria-label="Matching pages" hidden></div></div>
</nav>
<div class="wk-grid">
<button class="wk-menu" type="button" aria-expanded="false" aria-controls="wk-sides"></button>
<div class="wk-sides" id="wk-sides">
{chr(10).join(sides)}
</div>
<button class="wk-menu" type="button" aria-expanded="false" aria-controls="wk-tocs">On this page</button>
<div class="wk-tocs" id="wk-tocs">
{chr(10).join(tocs)}
<span class="drift-layer" aria-hidden="true"></span>
</div>
<div class="wk-pages">
{chr(10).join(articles)}
</div>
</div>"""
    return body, CSS, SCRIPT, "docs/wiki/ (nav.json and every page it names)"
