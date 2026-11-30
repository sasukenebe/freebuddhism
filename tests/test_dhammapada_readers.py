# SPDX-License-Identifier: 0BSD
"""Chapter layout, source-preservation, rights and legacy-route regressions."""
from copy import deepcopy
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/buddhist_canon_pipeline"))
import dhammapada_readers as dhp
import build_deploy_site as site
from public_site_catalog import navigation_nodes


class SourceProbe(HTMLParser):
    def __init__(self, source_only=False):
        super().__init__()
        self.text, self.tags, self.ids = [], [], []
        self.source_only, self.depth = source_only, 0

    def handle_starttag(self, tag, attrs):
        if self.source_only:
            if self.depth:
                self.depth += 1
            elif 'source-text' in dict(attrs).get('class', '').split():
                self.depth = 1
        self.tags.append(tag)
        if "id" in dict(attrs):
            self.ids.append(dict(attrs)["id"])

    def handle_data(self, data):
        if not self.source_only or self.depth:
            self.text.append(data)

    def handle_endtag(self, tag):
        if self.source_only and self.depth:
            self.depth -= 1


class DhammapadaReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layouts = dhp.load_layouts()["editions"]
        cls.records = []
        rows = json.loads((ROOT / "metadata/eligible-texts.json").read_text())["texts"]
        for row in rows:
            if row["collection"] != dhp.COLLECTION:
                continue
            version = "sujato" if row["translator"] == "Bhikkhu Sujato" else "suddhaso"
            body = (ROOT / row["local_path"]).read_text().split("\n\n", 1)[1]
            cls.records.append({**row, "version": version, "body": body})

    def bodies(self, author):
        return {r["canonical_id"]: r["body"] for r in self.records if r["version"] == author}

    def layout(self, number, author="sujato"):
        return next(r for r in self.layouts if r["chapter"] == number and r["edition"] == author)

    def test_all_existing_words_source_lines_and_anchors_survive(self):
        self.assertEqual(len(self.layouts), 51)
        for row in self.layouts:
            with self.subTest(chapter=row["chapter"], edition=row["edition"]):
                rendered, text = dhp.render_chapter(row, self.bodies(row["edition"]))
                probe = SourceProbe()
                probe.feed(rendered)
                self.assertEqual("".join(probe.text), "".join(text.splitlines()))
                self.assertEqual(len(probe.ids), len(set(probe.ids)))
                for source in row["records"]:
                    self.assertIn(self.bodies(row["edition"])[source["canonical_id"]], text)

    def test_source_group_without_verse_article_retains_208_anchor(self):
        body, _ = dhp.render_chapter(self.layout(15), self.bodies("sujato"))
        self.assertNotIn("<article id='dhp208'", body)
        self.assertIn('<span id="dhp208"></span>', body)
        self.assertIn("<article id='dhp207'", body)

    def test_local_zero_padded_anchor_and_upstream_anchor_both_survive(self):
        body, _ = dhp.render_chapter(self.layout(1), self.bodies("sujato"))
        probe = SourceProbe()
        probe.feed(body)
        self.assertIn("dhp1", probe.ids)
        self.assertIn("dhp01", probe.ids)

    def test_274_emphasis_and_pdf_span_bind_to_unchanged_words(self):
        layout = self.layout(20)
        body, text = dhp.render_chapter(layout, self.bodies("sujato"))
        self.assertIn("<em>This</em> is the path", body)
        spans = dhp.italic_spans(layout, text)
        self.assertEqual([text[s["start"]:s["end"]] for s in spans], ["This"])
        self.assertEqual(spans[0]["sha256"], dhp.sha("This"))

    def test_pdf_paragraph_groups_cover_source_lines_without_guessing_verse_groups(self):
        for row in self.layouts:
            _html, text = dhp.render_chapter(row, self.bodies(row["edition"]))
            groups = dhp.paragraph_line_groups(row)
            self.assertEqual(sum(groups), len(text.splitlines()))
            self.assertTrue(all(type(count) is int and count > 0 for count in groups))
        self.assertIn(4, dhp.paragraph_line_groups(self.layout(18)))

    def test_pdf_line_group_corruptions_fail_without_rendering(self):
        from render_cc0_reader import checked_pdf_line_groups
        for groups in ([], [True, 1], [0, 2], [3], [1], '2'):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                checked_pdf_line_groups('first\nsecond\n', groups)
        with self.assertRaises(ValueError):
            checked_pdf_line_groups('first\n\n', [2])
        self.assertIsNone(checked_pdf_line_groups('first\nsecond\n', None))
        self.assertEqual(checked_pdf_line_groups('first\nsecond\n', [2]), [2])

    def test_source_english_chapter_names_are_not_invented(self):
        names = dhp.chapter_titles()
        self.assertEqual(names[18, 'sujato'], 'Stains')
        self.assertEqual(names[18, 'suddhaso'], 'The Contaminant Chapter')

    @unittest.skipUnless(shutil.which('node'), 'Optional Node runtime for isolated JavaScript race fixture')
    def test_late_hash_request_cannot_scroll_back_after_a_newer_link(self):
        source = site._CONTINUOUS_READER_SCRIPT
        function = 'async function showLinkedText(){' + source.split('async function showLinkedText(){', 1)[1].split('showLinkedText();window.', 1)[0]
        harness = r'''
const assert=require('node:assert/strict');
async function run(source){
  const scrolls=[], releases=[];
  const location={hash:'#dhp01'};
  const document={getElementById:id=>({scrollIntoView:()=>scrolls.push(id)})};
  const observer={unobserve:()=>{}};
  const texts=['dhp01','dhp246'].map(id=>({aliases:[id],section:{dataset:{}},
    display:()=>new Promise(resolve=>releases.push(resolve))}));
  const load=new Function('location','document','observer','texts',source+';return showLinkedText;')(location,document,observer,texts);
  const first=load();location.hash='#dhp246';const second=load();
  releases[1]();await second;releases[0]();await first;
  return scrolls;
}
(async()=>{
  const source=JSON.parse(process.argv[1]);
  assert.deepEqual(await run(source),['dhp246']);
  const broken=source.replace('if(location.hash!==requestedHash)return;','');
  assert.notEqual(broken,source);
  assert.deepEqual(await run(broken),['dhp246','dhp01']);
})().catch(error=>{console.error(error);process.exitCode=1;});
'''
        subprocess.run([shutil.which('node'), '-e', harness, json.dumps(function)], check=True,
                       capture_output=True, text=True, timeout=10)

    def test_existing_attribution_is_used_in_chapter_choices(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dhp.write_readers(root, self.records, {}, render_pdfs=False)
            self.assertIn('>Bhante Suddhāso</a>', (root / dhp.PREFIX / '18/sujato.html').read_text())

    def test_changed_missing_and_extra_body_lines_fail(self):
        for suffix in ("changed", "", "\nextra\n"):
            bodies = self.bodies("sujato")
            bodies["Dhp 246"] += suffix
            if suffix:
                with self.assertRaises(ValueError):
                    dhp.render_chapter(self.layout(18), bodies)
        bodies = self.bodies("sujato")
        del bodies["Dhp 247"]
        with self.assertRaises(KeyError):
            dhp.render_chapter(self.layout(18), bodies)

    def test_active_unbalanced_and_duplicate_anchor_markup_rejected(self):
        for template in ('<script>{}</script>', '<span onclick="bad()">{}</span>',
                         '<p>{}</div>', '<span id="dup">{}</span><span id="dup"></span>'):
            row = deepcopy(self.layout(18))
            row["segments"][0]["template"] = template
            with self.assertRaises(ValueError):
                dhp.render_chapter(row, self.bodies("sujato"))

    def test_51_chapter_readers_complete_book_and_explicit_unavailability(self):
        with TemporaryDirectory() as directory:
            root, allowed = Path(directory), {}
            rows = dhp.write_readers(root, self.records, allowed, render_pdfs=False)
            self.assertEqual(len(rows), 51)
            path = root / dhp.PREFIX
            self.assertEqual((path / "18/index.html").read_bytes(), (path / "18/sujato.html").read_bytes())
            self.assertIn("dhp246", (path / "18/sujato.html").read_text())
            final = (path / "26/sujato.html").read_text()
            self.assertIn("unavailable for chapter 26", final)
            self.assertFalse((path / "26/suddhaso.html").exists())
            book = (path / "dhammapada-sujato.html").read_text()
            self.assertIn('id="chapter-26"', book)
            self.assertIn("id='dhp423'", book)
            source = SourceProbe(source_only=True)
            source.feed(book)
            bodies = self.bodies('sujato')
            expected = ''.join(''.join(bodies[r['canonical_id']].splitlines())
                               for layout in self.layouts if layout['edition'] == 'sujato'
                               for r in layout['records'])
            self.assertEqual(''.join(source.text), expected)
            self.assertIn('Next chapter — Sujato (Suddhāso unavailable)', (path / '25/suddhaso.html').read_text())
            self.assertTrue(all(r["rights"] for r in allowed.values()))
            self.assertTrue(all(source["license"] == "CC0-1.0" for r in allowed.values() for source in r["rights"]))

    def test_chapter_tree_is_closed_and_preserves_flat_verse_links(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            route = "sutta/" + dhp.COLLECTION + "/index.html"
            page = root / route
            page.parent.mkdir(parents=True)
            page.write_text('<html><head><title>Dhammapada</title></head><body><h1>Dhammapada</h1></body></html>')
            pages = {"sutta/" + dhp.COLLECTION + "/dhp246/index.html": {
                "canonical_id": "Dhp 246", "title": "Dhp 246", "collection": dhp.COLLECTION, "eligible": [{}]}}
            markup = site._collection_browse_markup(root, dhp.COLLECTION, pages, {dhp.COLLECTION}, navigation_nodes())
            self.assertEqual(markup.count('data-dhammapada-chapter="'), 26)
            self.assertNotIn("<details open", markup)
            self.assertIn("dhp246/index.html", markup)
            self.assertIn("Malavagga", markup)

    def test_empty_collection_fixture_can_render_source_defined_chapter_labels(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / 'sutta' / dhp.COLLECTION / 'index.html'
            page.parent.mkdir(parents=True)
            page.write_text('<html><head><title>Dhammapada</title></head><body><h1>Dhammapada</h1></body></html>')
            markup = site._collection_browse_markup(root, dhp.COLLECTION, {}, {dhp.COLLECTION}, navigation_nodes())
            self.assertEqual(markup.count('data-dhammapada-chapter="'), 26)
            self.assertIn('Stains', markup)

    def test_unmapped_excluded_reference_stays_in_flat_list_without_guessed_chapter(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / 'sutta' / dhp.COLLECTION / 'index.html'
            page.parent.mkdir(parents=True)
            page.write_text('<html><head><title>Dhammapada</title></head><body><h1>Dhammapada</h1></body></html>')
            pages = {'sutta/' + dhp.COLLECTION + '/historical/index.html': {
                'canonical_id': 'Dhp 2.21', 'title': 'Historical excluded source reference',
                'collection': dhp.COLLECTION, 'eligible': []}}
            markup = site._collection_browse_markup(root, dhp.COLLECTION, pages, {dhp.COLLECTION}, navigation_nodes())
            self.assertIn('data-canonical-id="Dhp 2.21"', markup)
            self.assertIn('no eligible local edition', markup)
            self.assertNotIn('href="historical/index.html"', markup)


if __name__ == "__main__":
    unittest.main()
