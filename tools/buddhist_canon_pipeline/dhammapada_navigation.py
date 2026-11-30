# SPDX-License-Identifier: 0BSD
"""Pinned Dhammapada chapter membership and plans referencing existing editions.

Only navigation metadata and the existing reference/eligible inventories are read.
No translation, private evidence, source layout, renderer or network is needed.
Verse membership does not imply one article or paragraph per verse: source groups
(including verses 207/208 sharing an article) belong to the layout integration.
Plans do not concatenate bodies, infer completeness or select a fallback edition.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from distribution_policy import distribution


ROOT = Path(__file__).resolve().parents[2]
COLLECTION = "khuddaka-nikaya/dhammapada"
_BASE = "/theravada/tipitaka/sutta/" + COLLECTION + "/"
_NAVIGATION = "metadata/dhammapada-navigation.json"
_REFERENCE = "metadata/sutta-reference-units.json"
_ELIGIBLE = "metadata/eligible-texts.json"
_REFERENCE_SHA256 = "7db5ea44168eb261e854897d0460e11b9ac832bf141d4dffc702614d118dec7f"
# Canonical UTF-8 JSON: sorted keys, compact separators, ensure_ascii=False.
# Pins the sourced names and root hashes without redistributing root snapshots.
_NAVIGATION_SHA256 = "72d64f3e2bdeb8b766df2a783cddc4344280f973879bc0e248f509e332c635ef"
_REFERENCE_ID = re.compile(r"Dhp\s+([0-9]+)(?:[-–]([0-9]+))?")
_SLUG = re.compile(r"dhp(?:([0-9]+)|-([0-9]+)-([0-9]+))")
_EDITIONS = {"sujato": "Bhikkhu Sujato", "suddhaso": "Bhante Suddhāso"}
_CHAPTER_KEYS = {"number", "unit_id", "start", "end", "verse_ids", "pali_name",
                 "name_segment", "source_key", "slug"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        _require(key not in result, "Duplicate JSON key: " + key)
        result[key] = value
    return result


def _read_json(raw: bytes) -> dict:
    return json.loads(raw, object_pairs_hook=_unique_object)


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _interval(identifier: str) -> tuple[int, int] | None:
    if not isinstance(identifier, str) or len(identifier) > 128:
        return None
    match = _REFERENCE_ID.fullmatch(identifier.strip())
    if match is None:
        return None
    first, last = int(match[1]), int(match[2] or match[1])
    return (first, last) if 1 <= first <= last <= 423 else None


def _slug(first: int, last: int) -> str:
    return f"dhp{first:02d}" if first == last else f"dhp-{first}-{last}"


def _chapter(data: dict, first: int, last: int) -> dict | None:
    return next((c for c in data["chapters"] if c["start"] <= first <= last <= c["end"]), None)


def _validate(data: dict, root: Path) -> list[dict]:
    _require(isinstance(data, dict) and type(data.get("schema_version")) is int
             and data["schema_version"] == 1, "Unsupported Dhammapada navigation schema")
    reference_bytes = (root / _REFERENCE).read_bytes()
    _require(hashlib.sha256(reference_bytes).hexdigest() == _REFERENCE_SHA256,
             "Pinned reference SHA-256 mismatch")
    reference = _read_json(reference_bytes)
    units = [r for r in reference["units"] if r["collection"] == COLLECTION]
    _require(len(units) == 26 and len({r["id"] for r in units}) == 26,
             "Expected 26 distinct Dhammapada reference units")
    units.sort(key=lambda r: int(r["id"][3:].split("-")[0]))
    chapters = data.get("chapters")
    _require(isinstance(chapters, list) and len(chapters) == 26, "Expected 26 chapters")
    sources = data.get("sources")
    _require(isinstance(sources, dict) and len(sources) == 26, "Expected 26 root source pins")
    verses = []
    for number, (chapter, unit) in enumerate(zip(chapters, units), 1):
        _require(isinstance(chapter, dict) and set(chapter) == _CHAPTER_KEYS,
                 "Invalid chapter fields")
        first, last = map(int, unit["id"][3:].split("-"))
        _require(all(type(chapter[k]) is int for k in ("number", "start", "end"))
                 and (chapter["number"], chapter["start"], chapter["end"]) == (number, first, last)
                 and chapter["unit_id"] == unit["id"] and chapter["slug"] == _slug(first, last),
                 "Chapter range/order/slug differs from reference: " + unit["id"])
        expected = [f"Dhp {n}" for n in range(first, last + 1)]
        _require(chapter["verse_ids"] == expected, "Missing/duplicate/out-of-order verse: " + unit["id"])
        verses.extend(expected)
        name = chapter["pali_name"]
        _require(isinstance(name, str) and name and name == name.strip()
                 and chapter["name_segment"] == f"dhp{first}:0.3",
                 "Invalid source chapter name/segment: " + unit["id"])
        key = "root:" + unit["id"]
        source = sources.get(key)
        _require(chapter["source_key"] == key and isinstance(source, dict)
                 and source.get("git_blob") == unit["git_blob"] and source.get("path") == unit["path"]
                 and source.get("commit") == reference["commit"]
                 and source.get("repository") == reference["repository"],
                 "Chapter source differs from pinned reference: " + unit["id"])
    _require(verses == [f"Dhp {n}" for n in range(1, 424)],
             "Expected exactly 423 distinct verses in chapter order")
    _require(_digest(data) == _NAVIGATION_SHA256, "Exact navigation/source/name pin mismatch")

    eligible = _read_json((root / _ELIGIBLE).read_bytes())
    rows = [r for r in eligible["texts"] if r["collection"] == COLLECTION]
    _require(len(rows) == 448 and Counter(r["translator"] for r in rows)
             == {_EDITIONS["sujato"]: 423, _EDITIONS["suddhaso"]: 25},
             "Expected exactly 423 Sujato verses and 25 Suddhaso chapters")
    rows.sort(key=lambda r: (r["canonical_id"], r["translator"]))
    _require(_digest(rows) == data["eligible_texts"]["collection_sha256"],
             "Eligible Dhammapada edition identity/rights/completeness pin mismatch")
    return rows


def validate_dhammapada_navigation(data: dict, root: str | Path = ROOT) -> None:
    """Validate without mutation; corrupt data or changed inventories raise ValueError.

    The complete reference-file hash is pinned. Only the Dhammapada projection of
    eligible-texts is pinned, so unrelated eligible-edition updates are harmless.
    Source names, root blob hashes and source SHA-256 values are pinned together.
    """
    _validate(data, Path(root))


def load_dhammapada_navigation(root: str | Path = ROOT) -> dict:
    """Read fresh public metadata and validate against this checkout's inventories."""
    data = _read_json((Path(root) / _NAVIGATION).read_bytes())
    validate_dhammapada_navigation(data, root)
    return data


@lru_cache(maxsize=1)
def _default_navigation() -> dict:
    # Never exposed directly: lookup results and chapter plans are caller-owned.
    return load_dhammapada_navigation()


def _navigation(root: str | Path) -> dict:
    return _default_navigation() if Path(root) == ROOT else load_dhammapada_navigation(root)


def chapter_for_reference(canonical_id: str, *, root: str | Path = ROOT) -> dict | None:
    """Return a fresh chapter for Dhp N[-M], or None for invalid/cross-chapter IDs.

    Positive ASCII numbers, outer whitespace, zero padding and en dashes work.
    This is a membership lookup, not authorization for a grouped edition.
    """
    interval = _interval(canonical_id)
    return deepcopy(_chapter(_navigation(root), *interval)) if interval else None


def chapter_for_slug(slug: str, *, root: str | Path = ROOT) -> dict | None:
    """Look up existing local slug spelling (dhp01, dhp-1-20), never an upstream ID.

    Noncanonical padding, paths, unknown verses and cross-chapter ranges return
    None. A range within a chapter identifies membership only, not article layout.
    """
    if not isinstance(slug, str) or len(slug) > 128:
        return None
    match = _SLUG.fullmatch(slug)
    if match is None:
        return None
    first = int(match[1] or match[2])
    last = int(match[3] or first)
    if not 1 <= first <= last <= 423 or slug != _slug(first, last):
        return None
    return deepcopy(_chapter(_navigation(root), first, last))


def _check_record(record: Mapping, expected: dict, edition: str, root: Path) -> None:
    # Flat eligible-text rows carry all fields. Builder records rename two fields
    # and obtain rights/completeness from the independently validated inventory.
    builder = "source_sha256" in record and "text_path" in record
    for key, value in expected.items():
        if key in {"local_path", "sha256"} and builder:
            continue
        if builder and key in {"rights_status", "completeness_status", "completeness_scope"}:
            if key not in record:
                continue
        _require(record.get(key) == value, "Edition metadata/rights changed: " + key)
    if builder:
        _require(record["source_sha256"] == expected["sha256"]
                 and Path(record["text_path"]) == root / expected["local_path"],
                 "Edition source hash/path changed")
        for key in ("local_path", "sha256"):
            _require(key not in record or record[key] == expected[key], "Edition metadata changed: " + key)
    interval = _interval(expected["canonical_id"])
    first, last = interval
    slug = _slug(first, last)
    routes = {"canonical_url": _BASE + slug + "/index.html",
              "reader_url": _BASE + slug + "/" + slug + "-" + edition + ".html",
              "continuous_anchor": slug, "edition": edition, "version": edition,
              "start": first, "end": last}
    for key, value in routes.items():
        _require(key not in record or record[key] == value, "Edition route/identity changed: " + key)
    if "html_path" in record:
        _require("output_root" in record and Path(record["html_path"])
                 == Path(record["output_root"]) / routes["reader_url"].lstrip("/"),
                 "Existing edition reader path changed")
    _require(distribution(record)["continuous_reader"], "Edition unavailable for combined reading")


def chapter_plan(records: Iterable[Mapping], *, root: str | Path = ROOT) -> list[dict]:
    """Return 26 fresh chapter plans, each with sujato/suddhaso edition choices.

    Supply eligible-text rows or collect_records builder records; other collections
    are ignored. All 448 pinned Dhp editions must be present exactly once. Changed
    identities, rights, completeness, hashes or routes fail closed with ValueError.
    Each choice has available, mode, records (the supplied objects), and references
    (fresh eligible metadata plus reader_url, canonical_url and anchor). Chapter 26
    explicitly has an unavailable Suddhaso choice with empty records/references.
    Available means eligible references exist, not verified translation completeness
    or approval of their source layout. Callers must not mutate the shared records.
    """
    root = Path(root)
    data = _read_json((root / _NAVIGATION).read_bytes())
    eligible = _validate(data, root)
    expected = {(r["canonical_id"], r["translator"]): r for r in eligible}
    supplied = {}
    authors = {translator: edition for edition, translator in _EDITIONS.items()}
    for record in records:
        _require(isinstance(record, Mapping), "Edition record must be a mapping")
        if record.get("collection") != COLLECTION:
            continue
        interval = _interval(record.get("canonical_id"))
        chapter = _chapter(data, *interval) if interval else None
        _require(chapter is not None, "Invalid/cross-chapter edition range")
        translator = record.get("translator")
        _require(isinstance(translator, str) and translator in authors, "Unreviewed Dhammapada edition")
        key = (record["canonical_id"], translator)
        _require(key in expected and key not in supplied, "Duplicate or unreviewed Dhammapada edition")
        _check_record(record, expected[key], authors[translator], root)
        _require("unit_id" not in record or record["unit_id"] == chapter["unit_id"],
                 "Edition chapter identity changed")
        supplied[key] = record
    _require(supplied.keys() == expected.keys(), "Missing existing Dhammapada verse/chapter edition")

    result = []
    for chapter in data["chapters"]:
        plan = deepcopy(chapter)
        plan["editions"] = {}
        for edition, translator in _EDITIONS.items():
            identifiers = chapter["verse_ids"] if edition == "sujato" else (
                [f"Dhp {chapter['start']}-{chapter['end']}"] if chapter["number"] < 26 else [])
            references, selected = [], []
            for identifier in identifiers:
                key = identifier, translator
                source = expected[key]
                first, last = _interval(identifier)
                slug = _slug(first, last)
                references.append({**source, "anchor": slug,
                                   "canonical_url": _BASE + slug + "/index.html",
                                   "reader_url": _BASE + slug + "/" + slug + "-" + edition + ".html"})
                selected.append(supplied[key])
            choice = {"available": bool(selected), "records": selected, "references": references,
                      "mode": ("ordered-existing-verses" if edition == "sujato" else "existing-chapter")
                      if selected else None}
            if not selected:
                choice["reason"] = "Suddhaso chapter 26 is unavailable in eligible readers."
            plan["editions"][edition] = choice
        result.append(plan)
    return result
