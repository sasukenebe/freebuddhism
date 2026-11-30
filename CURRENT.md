# Current path: complete Sutta Piṭaka coverage

Owner direction: November 12, 2026. This is the active project path, not a claim
that every text or translation has already been published.

## Priority and completion target

1. Provide at least one complete, correctly identified, legally redistributable
   English edition of every text in the Theravāda Sutta Piṭaka, including the
   Khuddaka collections represented by the reference inventory.
2. Fill missing texts and replace partial-only coverage before increasing the
   number of alternative translations of already covered texts.
3. Publish checked gap-filling batches without waiting for the entire collection.
4. Defer Abhidhamma until last. Preserve its existing sources and audit records,
   but do not resume Abhidhamma conversion, OCR, import or publication work while
   the Sutta Piṭaka coverage path remains unfinished.

Owner preference, November 13: prioritize preparing and checking Candana's
translations where available. Continue the missing-text and source-permission
tracks alongside that work; alternative editions are not newly filled corpus
gaps. This preference does not waive source-preservation, identity, completeness
or publication checks, and does not remove other translators' editions.

Use the broad existing Khuddaka collection scope, including Netti, Peṭakopadesa
and Milindapañha. Record the reference edition and grouped numbering explicitly;
do not pretend that different traditions have identical book or discourse counts.
Vinaya already published remains available; unrelated Vinaya expansion and
noncanonical author resources do not outrank missing Sutta Piṭaka texts.

## Current execution

- Build a reproducible inventory against pinned reference sources, not only the
  site's existing reader pages. Empty books must not disappear from the report.
- Keep text availability, completeness, source identity, reuse rights and actual
  deployment as separate fields. An unknown field is not a pass.
- Prioritize empty and thinly covered Khuddaka books: Niddesa, Buddhavaṃsa,
  Paṭisambhidāmagga and Vimānavatthu. Check every other collection too; a large
  translation count is not a complete-canon certificate.
- For each missing unit record a candidate source and its precise next blocker.
  Prefer existing native text/HTML/EPUB over a new OCR project. A complete verified
  source book can be presented intact while individual segmentation is reviewed.
- Prepare the largest cleared gap-filling batch. Keep source hashes, complete
  notices, numbering evidence, repetitions, notes and verse structure intact.
- Continue other cleared sources when one work needs permission or source review.
  Unavailable English translations or unresolved rights remain explicit gaps;
  never fabricate a translation, expansion or permission grant.

## Required release checks

Follow [authorised import requirements](docs/tasks/authorised-bulk-imports-2026-11-11.md)
and the [identity and archive safeguards](docs/tasks/license-archives-and-identity-gates-2026-11-12.md).
Require source preservation, discourse-content evidence for changed IDs, full
file-specific rights, reader/download regressions, clean builds and deployed-page
checks. Preserve the original homepage and established plain reading presentation.
Human proofreading remains separately recorded; automated agreement is not its
replacement. Author contact requires a separately approved exact message.

The verified live release is source df390a53eff31ac7d82cf6069e6e79f7350d94a1,
with 10,079 reader versions and nineteen standalone website-only Candana editions,
verified November 24. Translation choices start open; collection trees stay closed.
The [November 17 review follow-up](docs/tasks/source-fidelity-and-navigation-followup-2026-11-17.md)
addresses source emphasis, PDF presentation, edition availability and search
discoverability; Candana AN 6.106 and SN 41.1 are included in that live release.
SN 35.240, SN 45.55 and SN 47.41 are now published. Their complete enabled build,
38,461 deployed-file inventory, eighty public responses, desktop/mobile views and
two native keyboard journeys pass. No Pāli or human-proofreading approval follows.
AN 6.49 remains held because its original underlining is not supported.
AN 3.116's standalone source is checked privately but is not added over the existing
Candana Book 3 reader; the full build rejects that duplicate text/version identity.
These additions are alternative translations, not new identifier coverage. Counts include alternatives
and Vinaya; they are not counts of distinct complete suttas or human approvals.

Completed: the owner's November 24 direction removes our conservative
combined-reader and website-ZIP exclusion for the nineteen approved Candana editions.
The change preserves each translation body and all three permission conditions,
keeps public Git/source archives excluded, and leaves Sutta Friends' individual-only
limits unchanged. The full preview builds 10,079 readers and 31 ZIPs without broken
links. All 368 tests pass (eleven optional skips), as do exact-body checks for all
894 Candana editions and 2,821 other licensed editions. Eight sampled desktop/mobile
keyboard journeys enter the combined reader, switch translators and preserve text,
emphasis and conditions. The clean-source release, all 38,461 deployed-file hashes,
eighty public responses, 31 ZIP availability checks and eighteen sampled browser
views pass. This combined reading and website-download behavior is live. Ten staged
Candana MN sources remain
the next content-preparation batch; this build change does not add suttas or clear
unreviewed originals. See the [current follow-up](docs/tasks/source-fidelity-and-navigation-followup-2026-11-17.md).

Completed: [thematic Saṃyutta navigation](docs/samyutta-navigation.md)
from the checked names and membership map. Five books, all 56 saṃyuttas and their
source-defined chapters share the existing browsing and combined-reader controls.
Existing URLs, edition identities, numeric search/order, text and rights stay intact.
Collection branches remain closed and individual Translations remains open. This
change passes the full release and public checks and is live.

Current implementation: Dhammapada chapter-first reading, following the owner's
request to keep connected verses in context. The source-pinned navigation covers
26 chapters and 423 verse numbers without replacing the existing 448 edition
records, zero-padded verse routes, flat search, source text or rights. New chapter
and complete-book presentations reference the existing CC0 editions. All 51
available chapter layouts are checked against their pinned translation/template
files; original paragraph groups, verse lines and source emphasis are retained.
Suddhāso's chapter 26 remains unavailable because its pinned source lacks a line;
no replacement wording is supplied. Completeness labels remain UNKNOWN. This is
an implementation checkpoint, not a deployed Dhammapada release or Pāli approval.

## First execution checkpoint

The [coverage-first checkpoint](docs/tasks/sutta-coverage-first-2026-11-12.md)
records the pinned reference inventory, gap counts and the next prepared batch.
Machine-readable outputs are
[coverage](metadata/reports/sutta-coverage-current.json) and
[unresolved coverage CSV](metadata/reports/sutta-gaps-current.csv).
Regenerate with `python tools/buddhist_canon_pipeline/sutta_coverage.py` after
updating edition coverage; `--check` rejects stale outputs in local tests and CI.
These are source/build reports, not an assertion that unimported drafts are live.

The [individual-reader import](docs/tasks/suttafriends-individual-readers-2026-11-12.md)
publishes all 136 prepared Vv/Pv articles, filling 133 identifier gaps. It keeps
the original notices and excludes these editions from combined readers and site/
source archives. All 408 public HTML/TXT/PDF payloads match the validated build.
There remain 101 unmatched reference identifiers and 142 Milindapañha whole-book
alignment cases. Continue source/rights work on Niddesa, Paṭisambhidāmagga and
Buddhavaṃsa, plus content review of the two Apadāna numbering cases. Complete
publisher articles and matching identifiers do not close unverified completeness.

## Candana permission and processing review

On November 12 the owner supplied permission to republish Candana's sutta
translations on freebuddhism.org and reported sending the required confirmation.
Retain all three conditions: no content alterations, free of charge with no
monetization now or in future, and no use of the content for advertising. Keep
the correspondence private; do not infer public-repository or third-party archive
rights from the website permission or overwrite earlier exact-book grants.

The [persistent processing-register procedure](docs/candana-processing-review.md)
covers existing converted passages and standalone drafts. It preserves stable
IDs, original PDFs, both extractions, processing history and separate attributed
review findings outside the disposable build cache, with reviewer provenance
retained privately and human proofreading recorded separately. The first local batch
contains 123 whole-document drafts with matching text layers and clear opening
references, of which 115 lack an existing Candana reference. Another 89 standalone
offers remain held. These counts are source offers, not new public sutta readers
or full semantic/proofreading approval. Only the separately checked AN 4.171
website edition below has been newly published from these standalone drafts.

AN 4.171 now has an opt-in website-only reader recipe with pinned source/body/TXT
hashes and content-identity evidence. The original heading is retained in edition
details; both numbered sections and the closing words survive unchanged. PDFs and
translation bodies stay out of Git, and enabled builds require explicit staged
inputs. The full local preview passes with 10,061 reader versions, 31 archives and
zero broken local links. All 875 existing Candana readers and 2,821 other licensed
editions retain their checked bodies; the new HTML/TXT/PDF notices and archive/
combined-reader exclusions pass. This adds a Candana edition of an already covered
reference, not a newly filled identifier gap. It is now live following exact-source
CI, a complete worker build and server-side file verification. All 38,407 deployed
files match the checked inventory. Actual public reader/TXT/PDF, permission page,
canonical link and release bytes match; the homepage is unchanged. Desktop/mobile
viewport captures were checked. This is not a new human-proofreading approval.
Deployment now supports checked remote output without a local rebuild or bulk
checksum work. A successful default source build still omits optional editions;
production must retain explicit input/edition checks or their trusted completed
worker receipts bound to the exact output files. Abhidhamma remains deferred.
