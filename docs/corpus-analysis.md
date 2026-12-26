# Local corpus analysis (CLI first slice)

Scholion can calculate model-free observations for explicitly selected, already
indexed canonical transcript generations. This is an exploratory analysis, not
a new search engine, keyword inference, entity identity resolution, or a durable
research object. No model, network call, DuckDB extension or dependency is needed.
The existing BM25, semantic and hybrid ranking contracts are unchanged.

```shell
scholion library --json
scholion library analyze --transcript interview-a --transcript interview-b --method terms --ngram 2 --min-support 2
scholion library analyze --transcript interview-a --method kwic --query "rent increase" --limit 30
scholion library analyze --transcript interview-a --transcript interview-b --method abbreviations --language en
```

Repeat `--transcript` for each explicit source; optionally repeat `--language`
for exact segment language values. Unknown language is excluded when filtering.
The command emits JSON to stdout; treat it as private research material. It
creates no analysis database or research objects.

## Methods and interpretation

- **terms**: shared Unicode lexical boundaries and case-folded keys; contiguous
  1–3-token n-grams inside one segment. Document dispersion is the number of
  selected transcript documents containing a candidate, not the number of
  independent speakers/cases. `normalized_per_1000` uses the count of eligible
  n-gram positions, including common words, as its denominator. Select
  `--min-support` to filter by occurrence count. No stopword, stemming or
  language-specific segmentation policy is applied; lexical segmentation does
  not correctly word-segment every writing system. Adjacent lexical tokens may
  span punctuation but cannot cross canonical segment boundaries.
- **kwic**: an exact case-folded lexical phrase of 1–10 tokens, within a segment,
  in stable document-ID and canonical segment order; up to 80 original
  characters of context on either side. Counts include matches beyond the
  returned result limit. No inferred word timestamps.
- **abbreviations**: candidate pairs consisting of an uppercase 2–10-character
  short form and an explicitly adjacent multi-word long form. Bounded
  Schwartz–Hearst-inspired character alignment plus parenthetical patterns and
  English and French spoken cues are selected by the segment language
  (English: “or”, “also known as”, “abbreviated as”, “stands for”, “is short
  for”; French: “ou”, “en abrégé”, “signifie”, “est le sigle de”). Unknown
  or other languages use parenthetical cues only. The first aligned letter
  must begin a lexical token and the last must occur in the final candidate
  token. This is not a validated general multilingual acronym model.
  Multiple observed expansions remain separate. Lowercase ASR, spelled-out
  letters, one-word expansions, non-Latin acronyms, unmarked definitions
  and cross-segment expansion are not automatically resolved. A candidate
  is not a confirmed meaning.

## Explicitly reviewed glossaries

Supply a local, user-maintained JSON glossary only when undertaking abbreviation
analysis. The input is a user assertion that entries have been reviewed; Scholion
does not authenticate reviewers or treat the glossary as canonical transcript
evidence. It never creates or updates the glossary automatically.

```shell
scholion library analyze --transcript lecture-1 --transcript interview-2 \
  --method abbreviations --reviewed-glossary research-terms.json
```

Example schema (synthetic entries):

```json
{
  "schema_version": 1,
  "glossary_id": "research-terms",
  "entries": [
    {
      "entry_id": "nlp-computing",
      "short": "NLP",
      "long": "natural language processing",
      "aliases": ["nlp"],
      "languages": ["en"],
      "document_ids": ["lecture-1"]
    },
    {
      "entry_id": "nlp-psychology",
      "short": "NLP",
      "long": "neuro-linguistic programming",
      "languages": ["en"]
    }
  ]
}
```

Omitted scopes mean all explicitly selected documents/languages; nonempty scopes
are exact filters, combined with AND. Unknown language does not match an explicit
language restriction. Aliases are optional exact case-sensitive, single ASCII
alphanumeric tokens beginning with a letter (2–10 characters); no automatic
case-folding, spelling repair or substring matching. The short form is always
included. Supplying lowercase aliases such as `us` can conflate ordinary words;
the operator must choose them deliberately.

Analysis reports two independent channels:

- `results`: explicit observed short/long-form candidates, with their original
  quoted spans and detection rules. The glossary does not increase these counts.
- `glossary_mentions`: literal short-form or alias occurrences with the complete
  set of applicable reviewed entry IDs, an ambiguity flag, counts, document
  dispersion and original evidence spans. These are **possible meanings**, not
  confirmations of what a speaker intended. A single applicable entry does not
  establish its correctness. Multiple entries are preserved; one mention counts
  once, not once per possible expansion.

The report includes `reviewed_glossary` (ID, version, exact byte SHA-256, total
entry count), `glossary_references` (only the definitions referenced by returned
mentions), total mentions and eligible results before the output limit. The
user-owned glossary file is the reviewed input; retain it to reproduce the
report. The CLI does not yet have an app-managed glossary review/persistence
workflow. No glossary entry changes canonical transcripts or durable research.
JSON reports contain private evidence; review before sharing.

Glossary JSON must contain one versioned object, no unknown or duplicate keys,
1–512 unique entries, bounded fields, up to eight aliases per entry and at most
16 candidate definitions per literal surface. Input is capped at 256 KiB;
lookup comparisons share the corpus work/candidate ceilings. Invalid input or
exceeded limits fail before publishing a partial report.

Aggregate results rank by count, then document dispersion, then lexical key;
each contains the earliest representative original evidence span and (for
abbreviations) that example's detection rule. The JSON reports generation IDs
and hashes, the corpus fingerprint, request, method version, included/excluded
segments, eligible documents, tokens, opportunities, total matches and
eligible result count before the result limit. The fingerprint identifies
selected generations, not method settings. Use the request and method version
with the fingerprint (and exact glossary snapshot, when supplied) to reproduce results. Duplicate source hashes are refused
rather than silently counted twice. This does not detect partially overlapping
or re-encoded recordings.

## Custody and bounds

The indexed document IDs select the corpus; the analyzer reads canonical bytes
and verifies each document, source and generation hash against the index before
aggregation. Each example includes a segment-level evidence anchor, exact
half-open Python Unicode character offsets in its unchanged canonical segment,
surface and context. Reopening the anchor with the existing evidence locator
verifies the exact generation; the span verification also checks original
substring and context. The enclosing segment times are not claimed to be exact
word times. Stale/missing/ambiguous evidence or an exceeded limit fails without
publishing a partial report.

The first single-worker slice has conservative fixed ceilings: 100 documents,
16 MiB per canonical file, 64 MiB total canonical input, 250,000 lexical tokens,
50,000 candidate keys, 32,768 code points per segment, 128 code points per
token, 750,000 combined positions, matches and glossary lookup work, and 1,000
returned rows per channel.
The result limit is not a corpus sampling mechanism. These are admission
bounds, not measured resource guarantees. Large scopes must be made smaller.
Concurrent mutation of canonical files is not a transaction over the whole
corpus: the reported generation set identifies exactly what was read, and
navigation re-verifies that generation.

Desktop analysis presentation, exact word-time alignment, broader scope
adapters, speaker/case dispersion, TF-IDF/keyness, sparse collocations,
contextual disambiguation, dedicated app-managed durable review and resource coordinator
integration are subsequent slices. Do not enable FTS or VSS automatically.
