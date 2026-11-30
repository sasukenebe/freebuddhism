# SPDX-License-Identifier: 0BSD
"""Chapter reading projections from existing CC0 editions and pinned layouts.

This does not import translations or change edition/coverage identities. The
layout file contains source templates and segment hashes, never new wording.
"""
from __future__ import annotations

import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
COLLECTION = "khuddaka-nikaya/dhammapada"
PREFIX = "sutta/" + COLLECTION + "/chapters"
URL = "/theravada/tipitaka/" + PREFIX
LAYOUT_SHA256 = "04858d4268412d6055430200746a8e892a4a0d3f298d02d5bb44b9c4c8d07629"


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class SafeLayout(HTMLParser):
    """Reject active/unknown markup and unbalanced source templates."""
    tags = {"section", "article", "header", "ul", "li", "h1", "h2", "blockquote", "p", "span", "div", "em"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.tags or any(k not in {"id", "class", "data-source-id"} for k, _ in attrs):
            raise ValueError("Unknown Dhammapada source markup")
        for key, value in attrs:
            if not value or not re.fullmatch(r"[a-zA-Z0-9 _-]+", value):
                raise ValueError("Invalid source layout attribute")
            if key == "id":
                if value in self.ids:
                    raise ValueError("Duplicate source anchor")
                self.ids.append(value)
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError("Unbalanced Dhammapada source layout")


def load_layouts(root: Path = ROOT) -> dict:
    raw = (root / "metadata/dhammapada-layouts.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != LAYOUT_SHA256:
        raise ValueError("Dhammapada source-layout pin changed")
    return json.loads(raw)


def chapter_titles(root: Path = ROOT) -> dict[tuple[int, str], str]:
    """English navigation labels taken verbatim from checked source headings."""
    result = {}
    for layout in load_layouts(root)["editions"]:
        first = layout["records"][0]
        body = (root / first["local_path"]).read_text(encoding="utf-8").split("\n\n", 1)[1]
        if sha(body) != first["body_sha256"]:
            raise ValueError("Chapter heading source changed")
        key = layout["segments"][0]["id"].split(":")[0] + ":0.3"
        position = next(i for i, segment in enumerate(layout["segments"]) if segment["id"] == key)
        line = sum(segment["has_text"] for segment in layout["segments"][:position])
        heading = body.splitlines()[line]
        if sha(heading) != layout["segments"][position]["text_sha256"]:
            raise ValueError("Source chapter heading differs from its segment")
        result[layout["chapter"], layout["edition"]] = heading.removeprefix(str(layout["chapter"]) + ". ")
    return result


def render_chapter(layout: dict, bodies: dict[str, str]) -> tuple[str, str]:
    """Reapply source paragraph/line/emphasis structure to exact existing lines."""
    lines = []
    for record in layout["records"]:
        body = bodies[record["canonical_id"]]
        if sha(body) != record["body_sha256"]:
            raise ValueError("Dhammapada body changed: " + record["canonical_id"])
        lines.extend(body.splitlines())
    iterator = iter(lines)
    fragments = []
    for segment in layout["segments"]:
        text = next(iterator, None) if segment["has_text"] else ""
        if text is None or sha(text) != segment["text_sha256"]:
            raise ValueError("Dhammapada segment changed: " + segment["id"])
        rendered, cursor = [], 0
        for left, right in segment.get("em", []):
            if not 0 <= cursor <= left < right <= len(text):
                raise ValueError("Invalid source emphasis")
            rendered.extend((html.escape(text[cursor:left]), "<em>" + html.escape(text[left:right]) + "</em>"))
            cursor = right
        rendered.append(html.escape(text[cursor:]))
        fragments.append(segment["template"].format("".join(rendered)))
    if next(iterator, None) is not None:
        raise ValueError("Unconsumed Dhammapada source lines")
    source = "".join(fragments)
    probe = SafeLayout()
    probe.feed(source)
    probe.close()
    if probe.stack:
        raise ValueError("Unclosed Dhammapada source layout")
    # Keep upstream article groups: verse 208 is inside article 207. Add only
    # a non-text anchor at its first numbered segment, never another paragraph.
    seen = set()
    fragments = []
    for segment, fragment in zip(layout["segments"], _segment_fragments(layout, lines)):
        match = re.fullmatch(r"dhp(\d+):[1-9]\d*", segment["id"])
        if match and (number := int(match[1])) not in seen:
            seen.add(number)
            for anchor in dict.fromkeys((f"dhp{number}", f"dhp{number:02d}")):
                if anchor not in probe.ids:
                    fragment = '<span id="' + anchor + '"></span>' + fragment
        fragments.append(fragment)
    result = "".join(fragments)
    check = SafeLayout()
    check.feed(result)
    if check.stack or len(check.ids) != len(set(check.ids)):
        raise ValueError("Invalid generated chapter anchors")
    return result, "\n".join(lines) + "\n"


def _segment_fragments(layout: dict, lines: list[str]):
    iterator = iter(lines)
    for segment in layout["segments"]:
        text = next(iterator) if segment["has_text"] else ""
        cursor, parts = 0, []
        for left, right in segment.get("em", []):
            parts.extend((html.escape(text[cursor:left]), "<em>" + html.escape(text[left:right]) + "</em>"))
            cursor = right
        parts.append(html.escape(text[cursor:]))
        yield segment["template"].format("".join(parts))


def italic_spans(layout: dict, text: str) -> list[dict]:
    lines = iter(text.splitlines())
    spans, offset = [], 0
    for segment in layout["segments"]:
        if not segment["has_text"]:
            continue
        line = next(lines)
        for left, right in segment.get("em", []):
            spans.append({"start": offset + left, "end": offset + right,
                          "sha256": sha(line[left:right])})
        offset += len(line) + 1
    return spans


def paragraph_line_groups(layout: dict) -> list[int]:
    """Source paragraph membership, without assuming one paragraph per verse."""
    class Groups(HTMLParser):
        def __init__(self):
            super().__init__()
            self.current = None
            self.groups = []

        def handle_starttag(self, tag, attrs):
            if tag == "p":
                if self.current is not None:
                    raise ValueError("Nested source paragraph")
                self.current = 0

        def handle_endtag(self, tag):
            if tag == "p":
                if self.current:
                    self.groups.append(self.current)
                self.current = None

        def handle_data(self, text):
            if text:
                if self.current is None:
                    self.groups.append(1)
                else:
                    self.current += 1

    parser = Groups()
    for segment in layout["segments"]:
        parser.feed(segment["template"].format("X" if segment["has_text"] else ""))
    parser.close()
    if parser.current is not None or sum(parser.groups) != sum(s["has_text"] for s in layout["segments"]):
        raise ValueError("Source paragraph groups do not cover every segment")
    return parser.groups


def write_readers(tipitaka_root: Path, records: list[dict], allowed: dict, *, root: Path = ROOT,
                  render_pdfs: bool = True) -> list[dict]:
    from dhammapada_navigation import chapter_plan
    from distribution_policy import distribution
    from public_site_catalog import site_navigation
    from render_cc0_reader import render_pdf, verify_pdf_body

    chapters = chapter_plan(records, root=root)
    selected = [r for r in records if r.get("collection") == COLLECTION]
    by_key = {(r["canonical_id"], r["version"]): r for r in selected}
    edition_labels = {r["version"]: r["translator"] for r in selected}
    titles = chapter_titles(root)
    rows, book = [], []

    def write(relative, payload, kind, rights, archive=True):
        path = tipitaka_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        allowed[Path(relative)] = {"source": path, "kind": kind, "collection": COLLECTION,
                                   "archive": archive, "rights": rights}

    def page(title, body, controls):
        return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>' + html.escape(title) + '</title><style>'
                '.source-text .verse-line{display:block}.source-text{max-width:48em}'
                'button,input,select{font:inherit}</style></head><body>' + site_navigation()
                + '<h1>' + html.escape(title) + '</h1>' + controls + body + '</body></html>\n')

    for layout in load_layouts(root)["editions"]:
        chapter = chapters[layout["chapter"] - 1]
        edition = layout["edition"]
        sources = [by_key[r["canonical_id"], edition] for r in layout["records"]]
        if any(r["license"] != "CC0-1.0" or not distribution(r)["continuous_reader"]
               or not distribution(r)["site_archives"] for r in sources):
            raise ValueError("Chapter reading does not widen source rights")
        body, text = render_chapter(layout, {r["canonical_id"]: r["body"] for r in sources})
        italic = italic_spans(layout, text)
        first = sources[0]
        title = f'Dhammapada — Chapter {layout["chapter"]}: {chapter["pali_name"]} ({titles[layout["chapter"], edition]})'
        stem = f'{PREFIX}/{layout["chapter"]:02d}/{edition}'
        source_links = ' · '.join('<a href="' + html.escape(s["url"], quote=True) + '">'
                                  + label + '</a>' for s, label in zip(layout["sources"], ("Pinned translation", "Pinned source layout")))
        rights = ('<details><summary>Source and licence</summary><p>English translation by '
                  + html.escape(first["translator"]) + '. '
                  '<a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0-1.0</a>. '
                  + source_links + '</p><p>Chapter presentation of existing editions; wording is unchanged. '
                  'Translation completeness remains UNKNOWN; this is not human proofreading or Pāli approval.</p></details>')
        controls = '<p><a href="../../index.html">Dhammapada chapters</a> · <a href="' + edition + '.txt">TXT</a>'
        if render_pdfs:
            controls += ' · <a href="' + edition + '.pdf">PDF</a>'
        controls += '</p><details open><summary>Translations</summary><ul>'
        for alternative, label in edition_labels.items():
            controls += ('<li><a href="' + alternative + '.html">' + label + '</a></li>'
                         if alternative != "suddhaso" or layout["chapter"] < 26 else
                         '<li>' + html.escape(label) + ' — unavailable for chapter 26; the pinned source has a missing line.</li>')
        controls += '</ul></details>'
        controls += '<nav aria-label="Chapter navigation">'
        if layout["chapter"] > 1:
            controls += f'<a href="../{layout["chapter"] - 1:02d}/{edition}.html">Previous chapter</a> '
        if layout["chapter"] < 26:
            target = edition if edition != "suddhaso" or layout["chapter"] < 25 else "index"
            label = 'Next chapter' if target != "index" else 'Next chapter — Sujato (Suddhāso unavailable)'
            controls += f'<a href="../{layout["chapter"] + 1:02d}/{target}.html">{label}</a>'
        controls += '</nav>'
        document = page(title, '<div class="source-text">' + body + '</div>' + rights, controls)
        write(stem + '.html', document.encode(), 'html', sources)
        if edition == "sujato":
            write(f'{PREFIX}/{layout["chapter"]:02d}/index.html', document.encode(), 'html', sources, archive=False)
        header = (title + '\nTranslated by ' + first["translator"] + '\nLicense: CC0-1.0\n'
                  + '\n'.join('Source: ' + s["url"] for s in layout["sources"])
                  + '\nPresentation: Existing source words and source-defined chapter order.\n\n')
        write(stem + '.txt', (header + text).encode(), 'txt', sources)
        if render_pdfs:
            path = tipitaka_root / (stem + '.pdf')
            config = dict(canonical_id=f'Dhp {chapter["start"]}-{chapter["end"]}', title=title,
                          translator=first["translator"], source_url=layout["sources"][0]["url"],
                          source_revision=first["source_revision"], license="CC0-1.0",
                          license_url=first["license_url"], metadata_notes=[], body_italics=italic,
                          body_line_groups=paragraph_line_groups(layout))
            render_pdf(config, text, path)
            verify_pdf_body(path, text)
            allowed[Path(stem + '.pdf')] = {"source": path, "kind": "pdf", "collection": COLLECTION,
                                           "archive": True, "rights": sources}
        row = dict(chapter=layout["chapter"], edition=edition, url='/theravada/tipitaka/' + stem + '.html',
                   sources=sources, title=title, aliases=[f'dhp{n:02d}' for n in range(chapter["start"], chapter["end"] + 1)]
                   + [f'dhp-{chapter["start"]}-{chapter["end"]}'])
        rows.append(row)
        if edition == "sujato":
            book.append((row, body, text, sources, italic, paragraph_line_groups(layout)))
    # A complete-book projection is possible only for the existing 423-verse
    # Sujato edition. No incomplete Suddhāso book is advertised as complete.
    if len(book) != 26 or sum(len(row[3]) for row in book) != 423:
        raise ValueError("Complete Dhammapada book requires all 423 existing verses")
    book_stem = PREFIX + '/dhammapada-sujato'
    rights = [r for item in book for r in item[3]]
    body = '<div class="source-text">' + ''.join(
        '<section id="chapter-' + str(row["chapter"]) + '">' + fragment + '</section>'
        for row, fragment, _text, _sources, _italic, _groups in book) + '</div>'
    links = '<p><a href="../index.html">Dhammapada chapters</a> · <a href="dhammapada-sujato.txt">TXT</a></p>'
    if render_pdfs:
        links = links.replace('</p>', ' · <a href="dhammapada-sujato.pdf">PDF</a></p>')
    pinned_url = 'https://github.com/suttacentral/bilara-data/tree/' + rights[0]["source_revision"] + '/translation/en/sujato/sutta/kn/dhp'
    notice = '<p>English translation by Bhikkhu Sujato. <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0-1.0</a>. <a href="' + pinned_url + '">Pinned source chapters</a>. '
    notice += 'Compiled from all 423 existing verse editions in their 26 source-defined chapters; not a new translation or completeness approval.</p>'
    write(book_stem + '.html', page('Dhammapada — 26 chapters, 423 verses — Sujato', body, links + notice).encode(), 'html', rights)
    text = '\n'.join(item[2] for item in book)
    header = 'Dhammapada — 26 chapters, 423 verses\nTranslated by Bhikkhu Sujato\nLicense: CC0-1.0\nSource: ' + pinned_url + '\nSource revision: ' + rights[0]["source_revision"] + '\n\n'
    write(book_stem + '.txt', (header + text).encode(), 'txt', rights)
    if render_pdfs:
        italic, groups, offset = [], [], 0
        for _row, _fragment, chapter_text, _sources, spans, chapter_groups in book:
            italic.extend({**span, "start": span["start"] + offset, "end": span["end"] + offset}
                          for span in spans)
            offset += len(chapter_text) + 1
            if groups:
                groups.append(1)  # Explicit blank separator between chapters.
            groups.extend(chapter_groups)
        path = tipitaka_root / (book_stem + '.pdf')
        config = dict(canonical_id="Dhp 1-423", title="Dhammapada — 26 chapters, 423 verses",
                      translator=rights[0]["translator"], source_url=pinned_url,
                      source_revision=rights[0]["source_revision"], license="CC0-1.0",
                      license_url=rights[0]["license_url"], metadata_notes=[], body_italics=italic,
                      body_line_groups=groups)
        render_pdf(config, text, path)
        verify_pdf_body(path, text)
        allowed[Path(book_stem + '.pdf')] = {"source": path, "kind": "pdf", "collection": COLLECTION,
                                           "archive": True, "rights": rights}
    return rows
