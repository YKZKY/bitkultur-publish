# Editorial review records

Store one JSON document per publication in editorial/reviews/<publication-id>.json.
Never copy fictional fixture approval into a real record. The reviewer must actually
compare the entire approved Hungarian text against each complete translation and
verify the primary sources. An automated PASS checks the structure and consistency
of the evidence, not the truth or completeness of a reviewer's judgment.

## Required structure

- publication_id: filename stem; reference_language: hu; decision: PASS.
- reviewer: actual identified reviewer; reviewed_at: ISO 8601 UTC timestamp.
- review_method: actual method and scope, including language and grammar review.
- paths: hu, en, ru, de mapped to the four actual article index.html paths.
- sha256: the SHA-256 of each complete article file, by language.
- sources: ordered array of url, institution, title, date, verification (what was
  checked and what the source establishes), verified_at (timezone-aware timestamp).
- sections: ordered array matching every h2 id inside the article, last id sources.
  Each entry has id and coverage, an array of content units. Each unit contains id,
  claim (the Hungarian reference meaning) and languages with hu/en/ru/de records
  containing decision PASS, notes and excerpt (actual text in that section).
  Enumerate all arguments, examples, figures, caveats, explanations and conclusions,
  including source notes. A single generic statement does not demonstrate parity.
- lexicon: hu/en/ru/de maps of the same concept keys. Each concept entry has id
  (the language-specific glossary anchor), sha256 (normalized definition text),
  review_note (actual explanation/duplicate check).
- lexicon_review: actual review for missing terms and semantic duplicates.
  If there really are no relevant terms, use four empty maps and no_terms_reason.

Use stable shared h2 ids inside a single article element. The last h2 must be
id="sources". All four source lists must contain the same HTTPS URLs in the same
order. Keep canonical, hreflang, language navigation and term links accurate.
Run python3 -m unittest discover -s scripts -p 'test_editorial_gate.py' -v
and python3 scripts/editorial_gate.py. For hashes use Python:
sha(Path("path/to/index.html")) from editorial_gate, and
text_hash(Page(Path("hu/lexikon/index.html")).id_text["term-id"]).

The legacy baseline is immutable and only exempts byte-identical pre-policy articles.
It is not a content approval. Any changed legacy article requires a review record
covering all four corresponding language paths. DIGITAL BONDS content parity is open.
Do not put new articles into the legacy baseline.

A successful deployment must additionally pass verify_live.py on the actual
public URLs. GitHub branch-protection and required-review settings are independent
of these workflows. The owner must enforce the editorial-gate check on main and
protect changes to the policy, workflows, scripts, baseline and CODEOWNERS.

## Staged language releases (policy v1.3)

For owner-approved incremental releases without a full review record, add `editorial/releases/<publication-id>.json` with `publication_id` and `languages` (e.g. `["hu"]`). The declared set must equal the actual article files and include HU. Each released article must pass the same structural, source and link checks; section and source parity is checked across all released languages. Existing review records remain subject to the original four-language evidence requirements. Without a declaration the four-language default remains. Extend the declaration and all corresponding navigation when translations are published.
