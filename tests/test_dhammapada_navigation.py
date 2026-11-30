# SPDX-License-Identifier: 0BSD
"""Bounded chapter joins, provenance failures and existing edition identities."""

from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/buddhist_canon_pipeline"))
import dhammapada_navigation as dhp


class DhammapadaNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.navigation_bytes = (ROOT / "metadata/dhammapada-navigation.json").read_bytes()
        cls.reference_bytes = (ROOT / "metadata/sutta-reference-units.json").read_bytes()
        cls.eligible_bytes = (ROOT / "metadata/eligible-texts.json").read_bytes()
        cls.navigation = dhp.load_dhammapada_navigation(ROOT)
        cls.eligible = json.loads(cls.eligible_bytes)
        cls.records = [r for r in cls.eligible["texts"] if r["collection"] == dhp.COLLECTION]

    @contextmanager
    def inputs(self, *, navigation=None, reference=None, eligible=None, root=ROOT):
        payloads = {
            Path(root) / "metadata/dhammapada-navigation.json": self.navigation_bytes
            if navigation is None else json.dumps(navigation, ensure_ascii=False).encode(),
            Path(root) / "metadata/sutta-reference-units.json": self.reference_bytes
            if reference is None else reference,
            Path(root) / "metadata/eligible-texts.json": self.eligible_bytes
            if eligible is None else json.dumps(eligible, ensure_ascii=False).encode(),
        }

        def read(path):
            self.assertIn(path, payloads, "Runtime must read only three public metadata files")
            return payloads[path]

        with patch.object(Path, "read_bytes", autospec=True, side_effect=read):
            yield

    def test_exact_26_chapters_423_verses_and_existing_root_blob_pins(self):
        chapters = self.navigation["chapters"]
        self.assertEqual(len(chapters), 26)
        self.assertEqual([c["number"] for c in chapters], list(range(1, 27)))
        verses = [v for c in chapters for v in c["verse_ids"]]
        self.assertEqual(verses, [f"Dhp {n}" for n in range(1, 424)])
        self.assertEqual(len(set(verses)), 423)
        reference = json.loads(self.reference_bytes)
        units = {u["id"]: u for u in reference["units"] if u["collection"] == dhp.COLLECTION}
        self.assertEqual(set(units), {c["unit_id"] for c in chapters})
        self.assertEqual(hashlib.sha256(self.reference_bytes).hexdigest(),
                         self.navigation["reference"]["sha256"])
        for chapter in chapters:
            source = self.navigation["sources"][chapter["source_key"]]
            self.assertEqual(source["git_blob"], units[chapter["unit_id"]]["git_blob"])
            self.assertEqual(source["path"], units[chapter["unit_id"]]["path"])
            self.assertEqual(source["commit"], reference["commit"])
        self.assertEqual(chapters[0]["pali_name"], "Yamakavagga")
        self.assertEqual(chapters[17]["pali_name"], "Malavagga")
        self.assertEqual(chapters[-1]["pali_name"], "Brāhmaṇavagga")

    def test_public_projection_has_no_source_bodies_private_paths_or_english_names(self):
        serialized = json.dumps(self.navigation, ensure_ascii=False)
        for marker in ("/home/", "/tmp/", "utf8", "source_files", "product_pin", "translation-en-"):
            self.assertNotIn(marker, serialized)
        for chapter in self.navigation["chapters"]:
            self.assertNotIn("en", chapter)
            self.assertNotIn("english_name", chapter)
            self.assertNotIn("body", chapter)
            self.assertEqual(chapter["name_segment"], f"dhp{chapter['start']}:0.3")
        for source in self.navigation["sources"].values():
            self.assertEqual(len(source["sha256"]), 64)
            self.assertEqual(source["url"], "https://raw.githubusercontent.com/suttacentral/bilara-data/"
                             + source["commit"] + "/" + source["path"])

    def test_all_existing_local_verse_and_chapter_slugs_join(self):
        for chapter in self.navigation["chapters"]:
            self.assertEqual(dhp.chapter_for_slug(chapter["slug"]), chapter)
            for number in range(chapter["start"], chapter["end"] + 1):
                with self.subTest(number=number):
                    self.assertEqual(dhp.chapter_for_slug(f"dhp{number:02d}"), chapter)
                    self.assertEqual(dhp.chapter_for_reference(f"Dhp {number}"), chapter)
        for slug in ("dhp01", "dhp09", "dhp10", "dhp-1-20"):
            self.assertEqual(dhp.chapter_for_slug(slug)["number"], 1)

    def test_noncanonical_zero_padding_paths_and_invalid_slugs_do_not_join(self):
        for slug in ("dhp1", "dhp001", "dhp0001", "dhp-01-20", "dhp-1-020", "dhp-1-1",
                     "dhp0", "dhp00", "dhp424", "dhp-20-1", "dhp-0-20", "dhp-1-424",
                     "../dhp01", "/dhp01", "dhp01/index.html", "dhp01 ", "Dhp01", "dhp１",
                     "", None, 1, "dhp" + "9" * 129):
            with self.subTest(slug=slug):
                self.assertIsNone(dhp.chapter_for_slug(slug))

    def test_cross_chapter_groups_are_not_assigned_to_first_chapter(self):
        for identifier in ("Dhp 20-21", "Dhp 234-235", "Dhp 382-383", "Dhp 1-423"):
            self.assertIsNone(dhp.chapter_for_reference(identifier))
        for slug in ("dhp-20-21", "dhp-234-235", "dhp-382-383", "dhp-1-423"):
            self.assertIsNone(dhp.chapter_for_slug(slug))
        self.assertEqual(dhp.chapter_for_reference("Dhp 246-248")["number"], 18)
        self.assertEqual(dhp.chapter_for_reference("Dhp 207-208")["number"], 15)

    def test_invalid_references_are_bounded_and_normalization_is_explicit(self):
        for identifier in (None, 1, "", "dhp 1", "Dhp1", "Dhp 0", "Dhp 424", "Dhp 1.1",
                           "Dhp 20-1", "Dhp 1-424", "Dhp １", "Dhp 1 trailing", "Dhp -1",
                           "Dhp " + "9" * 129, "Dhp 1-" + "9" * 100):
            with self.subTest(identifier=identifier):
                self.assertIsNone(dhp.chapter_for_reference(identifier))
        self.assertEqual(dhp.chapter_for_reference(" Dhp 0246–0248 ")["number"], 18)

    def test_fresh_load_lookup_and_plan_metadata_cannot_corrupt_later_calls(self):
        loaded = dhp.load_dhammapada_navigation(ROOT)
        unchanged = deepcopy(loaded)
        self.assertIsNone(dhp.validate_dhammapada_navigation(loaded, ROOT))
        self.assertEqual(loaded, unchanged)
        loaded["chapters"][0]["verse_ids"].clear()
        lookup = dhp.chapter_for_slug("dhp01")
        lookup["verse_ids"].clear()
        lookup["pali_name"] = "Caller-local title"
        self.assertEqual(dhp.chapter_for_slug("dhp01"), self.navigation["chapters"][0])
        self.assertEqual(dhp.load_dhammapada_navigation(ROOT), self.navigation)

    def test_explicit_root_reads_only_public_metadata_and_needs_no_private_bundle(self):
        root = Path("/synthetic-dhammapada-checkout")
        with self.inputs(root=root):
            self.assertEqual(dhp.load_dhammapada_navigation(root=root), self.navigation)
            self.assertEqual(dhp.chapter_for_slug("dhp01", root=root)["number"], 1)
            self.assertEqual(dhp.chapter_for_reference("Dhp 423", root=root)["number"], 26)
            self.assertEqual(len(dhp.chapter_plan(self.records, root=root)), 26)

    def test_missing_duplicate_reordered_verse_and_wrong_name_range_source_fail(self):
        for fault in ("missing-verse", "duplicate-verse", "verse-order", "wrong-name", "wrong-segment",
                      "wrong-range", "wrong-slug", "wrong-blob", "wrong-source-sha", "wrong-source-path",
                      "wrong-source-url", "chapter-order", "schema-bool", "extra-body"):
            broken = deepcopy(self.navigation)
            chapter = broken["chapters"][0]
            source = broken["sources"][chapter["source_key"]]
            if fault == "missing-verse":
                chapter["verse_ids"].pop()
            elif fault == "duplicate-verse":
                chapter["verse_ids"][1] = chapter["verse_ids"][0]
            elif fault == "verse-order":
                chapter["verse_ids"].reverse()
            elif fault == "wrong-name":
                chapter["pali_name"] = "Invented name"
            elif fault == "wrong-segment":
                chapter["name_segment"] = "dhp1:0.4"
            elif fault == "wrong-range":
                chapter["end"] = 21
            elif fault == "wrong-slug":
                chapter["slug"] = "dhp-01-20"
            elif fault == "wrong-blob":
                source["git_blob"] = "0" * 40
            elif fault == "wrong-source-sha":
                source["sha256"] = "0" * 64
            elif fault == "wrong-source-path":
                source["path"] = source["path"].replace("dhp1-20", "dhp1-21")
            elif fault == "wrong-source-url":
                source["url"] = "https://example.invalid/unpinned"
            elif fault == "chapter-order":
                broken["chapters"].reverse()
            elif fault == "schema-bool":
                broken["schema_version"] = True
            elif fault == "extra-body":
                chapter["body"] = "Unpermitted content"
            unchanged = deepcopy(broken)
            with self.subTest(fault=fault):
                with self.assertRaises(ValueError):
                    dhp.validate_dhammapada_navigation(broken, ROOT)
                self.assertEqual(broken, unchanged)

    def test_duplicate_json_keys_fail_before_they_collapse(self):
        broken = self.navigation_bytes.replace(b'"pali_name":', b'"pali_name":"Invented", "pali_name":', 1)
        read_bytes = Path.read_bytes

        def read(path):
            return broken if path == ROOT / "metadata/dhammapada-navigation.json" else read_bytes(path)

        with patch.object(Path, "read_bytes", autospec=True, side_effect=read):
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key: pali_name"):
                dhp.load_dhammapada_navigation(ROOT)

    def test_changed_reference_bytes_fail_even_when_ids_match(self):
        with self.inputs(reference=self.reference_bytes + b"\n"):
            with self.assertRaisesRegex(ValueError, "reference SHA-256"):
                dhp.load_dhammapada_navigation(ROOT)

    def test_changed_eligible_rights_source_body_or_completeness_fail_at_load(self):
        for field, value in (("license", "UNSTATED"), ("rights_status", "RIGHTS_UNVERIFIED"),
                             ("license_url", "https://example.invalid/new-rights"),
                             ("body_sha256", "0" * 64), ("source_revision", "0" * 40),
                             ("completeness_status", "COMPLETE")):
            eligible = deepcopy(self.eligible)
            next(r for r in eligible["texts"] if r["collection"] == dhp.COLLECTION)[field] = value
            with self.subTest(field=field), self.inputs(eligible=eligible):
                with self.assertRaisesRegex(ValueError, "edition identity/rights/completeness pin"):
                    dhp.load_dhammapada_navigation(ROOT)

    def test_unrelated_eligible_updates_do_not_invalidate_dhammapada_projection(self):
        eligible = deepcopy(self.eligible)
        next(r for r in eligible["texts"] if r["collection"] != dhp.COLLECTION)["title"] = "Unrelated title"
        with self.inputs(eligible=eligible):
            self.assertEqual(dhp.load_dhammapada_navigation(ROOT), self.navigation)

    def test_plan_joins_448_original_records_once_in_order_without_mutating_them(self):
        records = deepcopy(self.records)
        unchanged = deepcopy(records)
        plans = dhp.chapter_plan(reversed(records), root=ROOT)
        self.assertEqual(records, unchanged)
        self.assertEqual(len(plans), 26)
        selected = [r for c in plans for e in c["editions"].values() for r in e["records"]]
        self.assertEqual(len(selected), 448)
        self.assertEqual({id(r) for r in selected}, {id(r) for r in records})
        self.assertEqual(sum(len(c["editions"]["sujato"]["records"]) for c in plans), 423)
        self.assertEqual(sum(len(c["editions"]["suddhaso"]["records"]) for c in plans), 25)
        for chapter in plans:
            choices = chapter["editions"]
            self.assertEqual([r["canonical_id"] for r in choices["sujato"]["references"]], chapter["verse_ids"])
            self.assertEqual(choices["sujato"]["mode"], "ordered-existing-verses")
            for choice in choices.values():
                self.assertTrue(all(r["completeness_status"] == "UNKNOWN" for r in choice["references"]))
                self.assertTrue(all(r["license"] == "CC0-1.0" for r in choice["references"]))
        plans[0]["verse_ids"].clear()
        plans[0]["editions"]["sujato"]["references"][0]["title"] = "Caller-local"
        self.assertEqual(dhp.chapter_plan(records)[0]["verse_ids"], self.navigation["chapters"][0]["verse_ids"])
        self.assertEqual(records, unchanged)

    def test_chapter18_context_references_preserve_both_edition_identities(self):
        chapter = dhp.chapter_plan(self.records)[17]
        sujato = chapter["editions"]["sujato"]
        suddhaso = chapter["editions"]["suddhaso"]
        self.assertEqual(len(sujato["references"]), 21)
        self.assertEqual([r["canonical_id"] for r in sujato["references"][11:14]],
                         ["Dhp 246", "Dhp 247", "Dhp 248"])
        self.assertEqual(suddhaso["mode"], "existing-chapter")
        self.assertEqual(len(suddhaso["records"]), 1)
        ref = suddhaso["references"][0]
        self.assertEqual(ref["canonical_id"], "Dhp 235-255")
        self.assertEqual(ref["title"], "The Contaminant Chapter")
        self.assertEqual(ref["anchor"], "dhp-235-255")
        self.assertEqual(ref["reader_url"], "/theravada/tipitaka/sutta/khuddaka-nikaya/dhammapada/"
                         "dhp-235-255/dhp-235-255-suddhaso.html")

    def test_zero_padded_existing_paths_are_preserved_in_plan_references(self):
        chapter = dhp.chapter_plan(self.records)[0]
        sujato = chapter["editions"]["sujato"]["references"][0]
        suddhaso = chapter["editions"]["suddhaso"]["references"][0]
        self.assertEqual(sujato["anchor"], "dhp01")
        self.assertEqual(sujato["canonical_url"], "/theravada/tipitaka/sutta/khuddaka-nikaya/dhammapada/dhp01/index.html")
        self.assertTrue(sujato["reader_url"].endswith("/dhp01/dhp01-sujato.html"))
        self.assertTrue(suddhaso["reader_url"].endswith("/dhp-1-20/dhp-1-20-suddhaso.html"))
        self.assertTrue(sujato["local_path"].endswith("/dhp1.txt"))

    def test_suddhaso_chapter26_is_explicitly_unavailable_without_text_or_fallback(self):
        chapter = dhp.chapter_plan(self.records)[25]
        self.assertEqual(len(chapter["editions"]["sujato"]["records"]), 41)
        choice = chapter["editions"]["suddhaso"]
        self.assertIs(choice["available"], False)
        self.assertIsNone(choice["mode"])
        self.assertEqual(choice["records"], [])
        self.assertEqual(choice["references"], [])
        self.assertIn("unavailable", choice["reason"])

    def test_shared_207_208_source_article_does_not_change_verse_membership(self):
        records = deepcopy(self.records)
        # Synthetic renderer annotations: the actual grouping is verified by the
        # separate source-layout integration, not inferred by this planner.
        for record in records:
            if record["canonical_id"] in {"Dhp 207", "Dhp 208"}:
                record["article_id"] = "dhp207"
        chapter = dhp.chapter_plan(records)[14]
        refs = chapter["editions"]["sujato"]["references"]
        self.assertEqual([r["anchor"] for r in refs[-2:]], ["dhp207", "dhp208"])
        selected = chapter["editions"]["sujato"]["records"][-2:]
        self.assertEqual([r["article_id"] for r in selected], ["dhp207", "dhp207"])
        self.assertNotIn("article_id", refs[-1])

    def test_missing_duplicate_fabricated_and_cross_chapter_records_fail(self):
        for fault in ("missing-verse", "missing-chapter", "duplicate-verse", "duplicate-chapter",
                      "cross-chapter", "fabricated-26", "new-translator", "wrong-unit"):
            records = deepcopy(self.records)
            if fault == "missing-verse":
                records.pop(0)
            elif fault == "missing-chapter":
                records = [r for r in records if r["canonical_id"] != "Dhp 1-20"]
            elif fault == "duplicate-verse":
                records.append(deepcopy(records[0]))
            elif fault == "duplicate-chapter":
                records.append(deepcopy(next(r for r in records if r["canonical_id"] == "Dhp 1-20")))
            elif fault == "cross-chapter":
                records[0]["canonical_id"] = "Dhp 20-21"
            elif fault == "fabricated-26":
                fake = deepcopy(next(r for r in records if r["canonical_id"] == "Dhp 1-20"))
                fake["canonical_id"] = "Dhp 383-423"
                records.append(fake)
            elif fault == "new-translator":
                records[0]["translator"] = "Unreviewed translator"
            elif fault == "wrong-unit":
                records[0]["unit_id"] = "dhp21-32"
            with self.subTest(fault=fault):
                with self.assertRaises(ValueError):
                    dhp.chapter_plan(records)

    def test_changed_supplied_rights_completeness_source_identity_and_routes_fail(self):
        faults = {"license": "UNSTATED", "rights_status": "RIGHTS_UNVERIFIED",
                  "completeness_status": "COMPLETE", "source_revision": "0" * 40,
                  "body_sha256": "0" * 64, "sha256": "0" * 64, "title": "Changed title",
                  "translator": "Unreviewed", "source_url": "https://example.invalid/source",
                  "reader_url": "/dhp1/dhp1-sujato.html", "continuous_anchor": "dhp1",
                  "canonical_url": "/dhp1/index.html", "version": "suddhaso",
                  "distribution": {"continuous_reader": False}}
        for field, value in faults.items():
            records = deepcopy(self.records)
            records[0][field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    dhp.chapter_plan(records)

    def builder_records(self):
        result = deepcopy(self.records)
        output_root = Path("/synthetic-reader-output")
        for record in result:
            record["source_sha256"] = record.pop("sha256")
            record["text_path"] = ROOT / record.pop("local_path")
            for key in ("rights_status", "completeness_status", "completeness_scope"):
                del record[key]
            edition = "sujato" if record["translator"] == "Bhikkhu Sujato" else "suddhaso"
            record["version"] = edition
            value = record["canonical_id"][4:]
            slug = "dhp-" + value if "-" in value else f"dhp{int(value):02d}"
            record["output_root"] = output_root
            record["html_path"] = output_root / ("theravada/tipitaka/sutta/" + dhp.COLLECTION) / slug / (slug + "-" + edition + ".html")
            record["body"] = "Synthetic opaque body; the planner must not parse or concatenate it."
        return result

    def test_builder_records_are_referenced_without_reading_or_rewriting_bodies(self):
        records = self.builder_records()
        unchanged = deepcopy(records)
        with self.inputs():
            plans = dhp.chapter_plan(records)
        self.assertIs(plans[0]["editions"]["sujato"]["records"][0], records[0])
        self.assertEqual(records, unchanged)
        self.assertNotIn("body", plans[0]["editions"]["sujato"]["references"][0])

    def test_builder_renamed_hash_path_rights_and_reader_routes_still_fail_closed(self):
        for field, value in (("source_sha256", "0" * 64), ("text_path", ROOT / "wrong.txt"),
                             ("html_path", Path("/synthetic-reader-output/wrong.html")),
                             ("rights_status", "RIGHTS_UNVERIFIED"),
                             ("completeness_status", "COMPLETE")):
            records = self.builder_records()
            records[0][field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    dhp.chapter_plan(records)

    def test_unrelated_collection_records_are_ignored(self):
        unrelated = {"collection": "majjhima-nikaya", "canonical_id": "MN 1"}
        plans = dhp.chapter_plan([unrelated, *self.records])
        self.assertEqual(len(plans), 26)
        self.assertTrue(all(unrelated is not r for c in plans for choice in c["editions"].values()
                            for r in choice["records"]))


if __name__ == "__main__":
    unittest.main()
