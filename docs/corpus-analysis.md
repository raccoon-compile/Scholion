# Local corpus analysis

This documentation describes the unreleased source-build stack (#323 → #324 → #325), not the current main branch or a production release. See the [qualification record](development/feature-integration-2026-12-26.md).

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
scholion library analyze --transcript interview-a --method collocations --min-support 3
scholion library analyze --transcript interview-a --reference-transcript interview-b --method keyness --language en --min-support 2
```

Repeat `--transcript` for each explicit source; optionally repeat `--language`
for exact segment language values. Unknown language is excluded when filtering.
The command emits JSON to stdout; treat it as private research material. It
creates no analysis database or research objects.

In the desktop application, open **Research → Corpus analysis and glossary**,
find and select indexed transcripts, choose the analysis method, and run it
locally. Open a representative result to verify its canonical generation, see
the exact highlighted source text and seek to its containing segment. The
desktop bridge splits the original Python code-point span before sending it
to JavaScript (which uses UTF-16 offsets). No guessed word timestamps.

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
- **abbreviations**: candidate pairs consisting of a cased uppercase Unicode 2–10-character
  alphanumeric short form and an explicitly adjacent multi-word long form. Bounded
  Schwartz–Hearst-inspired character alignment plus parenthetical patterns and
  English, French, Spanish and German spoken cues are selected by the segment language
  (English: “or”, “also known as”, “abbreviated as”, “stands for”, “is short
  for”; French: “ou”, “en abrégé”, “signifie”, “est le sigle de”;
  Spanish: “significa”, “son las siglas de”; German: “steht für”,
  “ist die Abkürzung für”). Unknown
  or other languages use parenthetical cues only. Accents may be ignored for individual character alignment only. The first aligned letter
  must begin a lexical token and the last must occur in the final candidate
  token. This is not a validated general multilingual acronym model.
  Multiple observed expansions remain separate. Lowercase ASR, spelled-out
  letters, one-word expansions, uncased writing systems, punctuation-heavy short forms, unmarked definitions
  and cross-segment expansion are not automatically resolved. A candidate
  is not a confirmed meaning.

## Statistical corpus exploration

Choose **Words that occur together (logDice)** or **Compare two corpora
(keyness)** in the desktop analysis selector, before selecting recordings.
Comparison exposes separate focus and reference checkboxes; select at least
one recording in each. Both scopes share the same optional segment language
filter and the original resource ceilings, including a combined 100-document
limit. The CLI uses repeated `--transcript` for focus and
`--reference-transcript` for reference. A document ID or identical source
recording cannot appear more than once across both sets. Both comparison scopes
must have eligible lexical tokens.

- **collocations**: ordered adjacent pairs of normalized lexical tokens within
  one canonical segment (punctuation may intervene). Count both unigram
  marginals over all eligible tokens, including singleton segments, and
  pair occurrences across every eligible adjacent position. Score
  `14 + log2(2 × pair_count / (left_frequency + right_frequency))`,
  following [Rychlý (2008)](https://www.sketchengine.co.uk/wp-content/uploads/2015/03/Lexicographer-Friendly_2008.pdf).
  The ceiling is 14, which is possible only when both marginals equal the
  pair count. A minimum of two occurrences is enforced even if a lower
  minimum support is supplied. Rank by descending score, then combined
  count, document dispersion and lexical key. This slice does not infer
  syntactic relations, unordered or discontinuous collocations.
- **keyness**: compare unigram frequencies between the explicitly selected
  focus/reference scopes. Each term forms a 2×2 table of term vs other lexical
  tokens in each scope. Report the full likelihood-ratio statistic
  `G² = 2 × sum(O × ln(O/E))` over the four cells, omitting zero observed
  cells; expected cells assume an equal term rate across scopes. Report
  per-1,000 rates, raw counts, and raw rate direction via integer
  cross-products. Report effect size as smoothed log ratio
  `log2(((focus_count + 0.5)/(focus_tokens + 1)) / ((reference_count + 0.5)/(reference_tokens + 1)))`;
  adding 0.5 to every table cell keeps ratios finite where one side has zero
  occurrences. The smoothed effect can differ from raw direction when
  support is tiny and scopes differ substantially in size. Sort by descending
  unsigned G², then combined count, dispersion and lexical key; equal raw
  rates are omitted. Minimum support uses combined occurrences. Report
  focus/reference token denominators and a representative exact evidence
  span from each scope where the term actually occurs. A reference-only
  term has a reference example, never a manufactured focus example.

The statistical method version is `corpus-statistics-v1`; existing lexical
methods retain their version. The corpus fingerprint identifies the union
of exact generations independently of group membership. The request includes
the two explicit scopes and settings, so swapping focus/reference preserves
the fingerprint but not the report. The report never stores durable
inferences or changes canonical evidence. Scores are exploratory association
and contrast measures, **not semantic relationships, p-values, independent
observations or causal evidence**. Shared speakers, repeated material,
transcription errors, language composition and differing sample sizes may
affect results. Inspect both rates and actual evidence; use the same
language filter for linguistically comparable data.

## Explicitly reviewed glossaries

Most users should use the desktop form; a JSON file is optional for automation. For example, enter `RBC` as the short form and `Royal Bank of Canada` as the meaning, then deliberately select the applicable recordings/language. Add a separate entry if the same letters have a different meaning in another context. Scholion keeps both rather than choosing a meaning for the speaker.

Use the desktop glossary form to enter the short form, meaning, optional
literal aliases (one per line), optional language and optional selected
transcript scope. Save, edit or remove a definition explicitly. The workspace
glossary is durable in the existing authoritative research SQLite database,
with retained immutable revisions and optimistic concurrency. The initial
editor supports one workspace glossary (up to 512 entries and 96 KiB), not
separate named glossary collections or reviewer authentication. Portable-project
backup and restore preserve every retained workspace glossary revision and validate
each bounded stored snapshot against the closed SQLite schema inventory. Scope
identities and original payload bytes are preserved, including definitions scoped
to recordings no longer in the library. An unknown or damaged schema rejects
backup rather than discarding glossary knowledge. Read-only
CLI reproduction of a retained revision:

```shell
scholion library analyze --transcript lecture-1 --method abbreviations \
  --workspace-glossary-revision 1
```

Alternatively, supply a local, user-maintained JSON glossary only when undertaking abbreviation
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
language restriction. Short forms and aliases are exact case-sensitive Unicode literal expressions
of 1–64 code points with letters or numbers, including punctuation and
internal ordinary spaces. No automatic case-folding, normalization, spelling
repair or substring matching inside adjacent word characters (including marks
and internal apostrophes). Distinct explicitly supplied overlapping surfaces
are counted separately. Conservative boundaries can miss adjacent terms in
unsegmented writing systems; exact glossary matching does not translate or
disambiguate them. The matcher charges character traversals and scope
comparisons against the shared work ceiling. The short form is always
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
mentions), total mentions and eligible results before the output limit. For file input, retain the exact bytes to reproduce the report. Desktop reports
also retain the selected workspace revision number; the stored snapshot is
retained even when entries are edited or removed. No glossary entry changes
canonical transcripts, existing notes or retrieval ranking.
JSON reports contain private evidence; review before sharing.

Glossary JSON must contain one versioned object, no unknown or duplicate keys,
1–512 unique entries, bounded fields, up to eight aliases per entry and at most
16 candidate definitions per literal surface. Input is capped at 256 KiB;
lookup comparisons share the corpus work/candidate ceilings. Invalid input or
exceeded limits fail before publishing a partial report.

Frequency and abbreviation results rank by count, then document dispersion, then lexical key;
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
50,000 combined candidate and collocation marginal keys, 32,768 code points per segment, 128 code points per
token, 750,000 combined positions, matches, collocation marginal counting and glossary lookup work, and 1,000
returned rows per channel.
The result limit is not a corpus sampling mechanism. These are admission
bounds, not measured resource guarantees. Large scopes must be made smaller.
Concurrent mutation of canonical files is not a transaction over the whole
corpus: the reported generation set identifies exactly what was read, and
navigation re-verifies that generation.

Exact word-time alignment, broader scope adapters, speaker/case dispersion,
TF-IDF per-document salience, non-adjacent collocations, contextual disambiguation, evidence-linked
definition acceptance, named glossaries and resource coordinator integration
are subsequent slices. The separate resource-coordination candidate #315 does not automatically parallelize this analyzer. The desktop form does not yet import/export glossary
files or provide historical revision browsing; retained revisions are
available to CLI reproduction. Do not enable FTS or VSS automatically.
