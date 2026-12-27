import { useState } from "react";
import type { FormEvent } from "react";
import type { DesktopClient } from "./api/desktop";
import { corpusClient } from "./api/corpus";
import type {
  CorpusDocument,
  CorpusMethod,
  CorpusReport,
  CorpusSpan,
  GlossaryEntry,
  GlossarySnapshot,
  OpenCorpusEvidence,
} from "./api/corpus";
import { EvidenceReader } from "./EvidenceReader";
import { formatEvidenceTime } from "./format";
import "./corpus-analysis.css";

const languageNames = new Intl.DisplayNames(["en"], {
  type: "language",
  fallback: "code",
});
function languageName(code: string) {
  try {
    return languageNames.of(code) ?? code;
  } catch {
    return code;
  }
}
function blank(): GlossaryEntry {
  return {
    entry_id: crypto.randomUUID(),
    short: "",
    long: "",
    aliases: [],
    languages: [],
    document_ids: [],
  };
}
function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Scholion could not complete the request.";
}

export function CorpusAnalysisPanel({
  client,
  onResearchChanged,
}: {
  client: DesktopClient;
  onResearchChanged: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [snapshot, setSnapshot] = useState<GlossarySnapshot | null>(null);
  const [docs, setDocs] = useState<CorpusDocument[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [reference, setReference] = useState<string[]>([]);
  const [minSupport, setMinSupport] = useState(2);
  const [editing, setEditing] = useState<GlossaryEntry | null>(null);
  const [aliases, setAliases] = useState("");
  const [analysisLanguage, setAnalysisLanguage] = useState("");
  const [method, setMethod] = useState<CorpusMethod>("abbreviations");
  const [query, setQuery] = useState("");
  const [ngram, setNgram] = useState(1);
  const [useGlossary, setUseGlossary] = useState(true);
  const [report, setReport] = useState<CorpusReport | null>(null);
  const [opened, setOpened] = useState<OpenCorpusEvidence | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setStatus("");
    try {
      await action();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }
  async function loadPage(page: number) {
    const next = await corpusClient.documents(page, filter);
    setDocs(next.documents);
    setTotal(next.total);
    setOffset(page);
  }
  function startEditing(entry: GlossaryEntry) {
    setEditing(entry);
    setAliases(entry.aliases.join("\n"));
    setError(null);
  }
  async function saveEntries(entries: GlossaryEntry[]) {
    if (!snapshot) return;
    const next = await corpusClient.save(snapshot.revision, entries);
    setSnapshot(next);
    setEditing(null);
    setReport(null);
    setOpened(null);
    setStatus("Glossary saved locally.");
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!snapshot || !editing) return;
    const entry = {
      ...editing,
      short: editing.short.trim(),
      long: editing.long.trim(),
      aliases: aliases
        .split("\n")
        .map((value) => value.trim())
        .filter(Boolean),
    };
    const same = snapshot.entries.some(
      (item) => item.entry_id === entry.entry_id,
    );
    await run(() =>
      saveEntries(
        same
          ? snapshot.entries.map((item) =>
              item.entry_id === entry.entry_id ? entry : item,
            )
          : [...snapshot.entries, entry],
      ),
    );
  }
  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setReport(null);
    setOpened(null);
    await run(async () => {
      const next = await corpusClient.analyze({
        document_ids: selected,
        method,
        languages: analysisLanguage ? [analysisLanguage] : [],
        query: method === "kwic" ? query.trim() : "",
        ngram: method === "terms" ? ngram : 1,
        reference_document_ids: method === "keyness" ? reference : [],
        min_support: method === "collocations" || method === "keyness" ? minSupport : 1,
        glossary_revision:
          method === "abbreviations" && useGlossary && snapshot?.entries.length
            ? snapshot.revision
            : null,
      });
      setReport(next);
      setStatus("Analysis complete.");
    });
  }
  async function open(span: CorpusSpan) {
    setOpened(null);
    await run(async () => setOpened(await corpusClient.open(span)));
  }
  const languages = [
    ...new Set([
      "en",
      "fr",
      "es",
      "de",
      "hi",
      "ar",
      "zh",
      "ja",
      "ko",
      "ru",
      ...docs.flatMap((item) => (item.language ? [item.language] : [])),
      ...(editing?.languages ?? []),
    ]),
  ];
  function quote(span: CorpusSpan, label = "Open evidence") {
    return (
      <>
        <p className="corpus-quote">
          {span.left}
          <mark>{span.surface}</mark>
          {span.right}
        </p>
        <button
          type="button"
          className="quiet-button"
          disabled={busy}
          onClick={() => void open(span)}
        >
          {label} · {formatEvidenceTime(span.anchor.start_seconds)}
        </button>
      </>
    );
  }

  return (
    <section
      className="research-anchor-review corpus-panel"
      aria-labelledby="corpus-heading"
    >
      <div className="result-group-heading">
        <h2 id="corpus-heading">Corpus analysis and glossary</h2>
        <button
          type="button"
          className="quiet-button"
          aria-expanded={expanded}
          disabled={busy || editing !== null}
          onClick={() => {
            if (expanded) {
              setExpanded(false);
              return;
            }
            setExpanded(true);
            if (snapshot !== null) return;
            void run(async () => {
              setSnapshot(await corpusClient.glossary());
              await loadPage(0);
            });
          }}
        >
          {expanded ? "Collapse" : "Open corpus tools"}
        </button>
      </div>
      {expanded && (
        <>
          <p>
            Explore words, phrases and abbreviations in selected transcripts.
            Definitions you save stay in your private research workspace.
          </p>
          {error && (
            <p role="alert" className="error-banner">
              {error}
            </p>
          )}
          <p role="status">{busy ? "Working locally…" : status}</p>
          <div className="corpus-editor">
            <label htmlFor="corpus-method">Analysis</label>
            <select
              disabled={busy}
              id="corpus-method"
              value={method}
              onChange={(event) => {
                const next = event.target.value as CorpusMethod;
                setMethod(next);
                if (next !== "keyness") setReference([]);
                setMinSupport(2);
                setReport(null);
                setOpened(null);
              }}
            >
              <option value="abbreviations">
                Abbreviations and glossary mentions
              </option>
              <option value="terms">Common words and phrases</option>
              <option value="kwic">Phrase in context</option>
              <option value="collocations">Words that occur together (logDice)</option>
              <option value="keyness">Compare two corpora (keyness)</option>
            </select>
          </div>
          <h3>Choose transcripts</h3>
          {method === "keyness" && (
            <p>Choose separate focus and reference recordings. Each recording can belong to only one group.</p>
          )}
          <form
            className="corpus-filter"
            onSubmit={(event) => {
              event.preventDefault();
              void run(() => loadPage(0));
            }}
          >
            <label htmlFor="corpus-document-filter">Find recordings</label>
            <input
              disabled={busy}
              id="corpus-document-filter"
              value={filter}
              maxLength={200}
              onChange={(event) => setFilter(event.target.value)}
            />
            <button disabled={busy} type="submit">
              Find
            </button>
          </form>
          <div className="corpus-document-list">
            {docs.map((doc) => (
              <div key={doc.document_id}>
                <label>
                  <input
                    type="checkbox"
                    checked={selected.includes(doc.document_id)}
                    disabled={
                      busy ||
                      reference.includes(doc.document_id) ||
                      (!selected.includes(doc.document_id) &&
                        selected.length + reference.length >= 100)
                    }
                    onChange={(event) => {
                      setSelected((current) =>
                        event.target.checked
                          ? [...current, doc.document_id]
                          : current.filter((id) => id !== doc.document_id),
                      );
                      setReport(null);
                      setOpened(null);
                    }}
                  />{" "}
                  {method === "keyness" ? "Focus: " : ""}{doc.name}{" "}
                  <small>
                    ({doc.language ? languageName(doc.language) : "Language unknown"}) · {doc.document_id}
                  </small>
                </label>
                {method === "keyness" && (
                  <label>
                    <input
                      type="checkbox"
                      checked={reference.includes(doc.document_id)}
                      disabled={
                        busy || selected.includes(doc.document_id) ||
                        (!reference.includes(doc.document_id) && selected.length + reference.length >= 100)
                      }
                      onChange={(event) => {
                        setReference((current) =>
                          event.target.checked
                            ? [...current, doc.document_id]
                            : current.filter((id) => id !== doc.document_id),
                        );
                        setReport(null);
                        setOpened(null);
                      }}
                    />{" "}
                    Reference: {doc.name}
                  </label>
                )}
              </div>
            ))}
            {docs.length === 0 && <p>No matching indexed transcripts.</p>}
          </div>
          <p>
            {method === "keyness"
              ? `${selected.length} focus · ${reference.length} reference (maximum 100 combined).`
              : `${selected.length} selected (maximum 100).`}{" "}
            <button
              className="quiet-button"
              disabled={busy || !(selected.length + reference.length)}
              type="button"
              onClick={() => {
                setSelected([]);
                setReference([]);
                setReport(null);
                setOpened(null);
              }}
            >
              Clear selection
            </button>
          </p>
          <div className="corpus-actions">
            <button
              type="button"
              disabled={busy || offset === 0}
              onClick={() =>
                void run(() => loadPage(Math.max(0, offset - 100)))
              }
            >
              Previous
            </button>
            <span>
              {total ? offset + 1 : 0}–{Math.min(offset + 100, total)} of{" "}
              {total}
            </span>
            <button
              type="button"
              disabled={busy || offset + 100 >= total}
              onClick={() => void run(() => loadPage(offset + 100))}
            >
              Next
            </button>
          </div>
          <h3>Reviewed glossary</h3>
          <p>
            Save meanings you know. A matching abbreviation is not proof of a
            speaker’s intended meaning.
          </p>
          {!snapshot && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  setSnapshot(await corpusClient.glossary());
                  await loadPage(0);
                })
              }
            >
              Retry loading glossary
            </button>
          )}
          {snapshot && (
            <>
              <div className="corpus-actions">
                <button
                  type="button"
                  disabled={
                    busy || editing !== null || snapshot.entries.length >= 512
                  }
                  onClick={() => startEditing(blank())}
                >
                  Add definition
                </button>
                <button
                  type="button"
                  disabled={busy}
                  className="quiet-button"
                  onClick={() =>
                    void run(async () => {
                      setSnapshot(await corpusClient.glossary());
                      setReport(null);
                      setOpened(null);
                      if (editing)
                        setStatus(
                          "Saved definitions reloaded. Your draft is unchanged; compare before saving.",
                        );
                    })
                  }
                >
                  Reload glossary
                </button>
              </div>
              {snapshot.entries.length === 0 && !editing && (
                <p>No reviewed definitions yet.</p>
              )}
              {snapshot.entries.map((entry) => (
                <article className="corpus-entry" key={entry.entry_id}>
                  <div>
                    <strong>{entry.short}</strong> — {entry.long}
                    <p>
                      {entry.aliases.length
                        ? "Other spellings: " + entry.aliases.join(", ")
                        : "Exact spelling only"}{" "}
                      ·{" "}
                      {entry.languages.length
                        ? entry.languages.map(languageName).join(", ")
                        : "Any language"}{" "}
                      ·{" "}
                      {entry.document_ids.length
                        ? entry.document_ids.length + " specific transcripts"
                        : "Any transcript"}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="quiet-button"
                    disabled={busy || editing !== null}
                    onClick={() => startEditing(entry)}
                  >
                    Edit {entry.short}
                  </button>
                </article>
              ))}
              {editing && (
                <form
                  className="corpus-editor"
                  onSubmit={(event) => void save(event)}
                >
                  <label htmlFor="gloss-short">
                    Abbreviation or short form
                  </label>
                  <input
                    disabled={busy}
                    id="gloss-short"
                    autoFocus
                    required
                    maxLength={64}
                    value={editing.short}
                    onChange={(event) =>
                      setEditing({ ...editing, short: event.target.value })
                    }
                  />
                  <label htmlFor="gloss-long">Full meaning</label>
                  <input
                    disabled={busy}
                    id="gloss-long"
                    required
                    maxLength={160}
                    value={editing.long}
                    onChange={(event) =>
                      setEditing({ ...editing, long: event.target.value })
                    }
                  />
                  <label htmlFor="gloss-aliases">
                    Other spellings (optional, one per line)
                  </label>
                  <textarea
                    disabled={busy}
                    id="gloss-aliases"
                    rows={3}
                    maxLength={520}
                    value={aliases}
                    onChange={(event) => setAliases(event.target.value)}
                    placeholder={"N.L.P.\nN L P"}
                  />
                  <label htmlFor="gloss-language">Language</label>
                  <select
                    disabled={busy}
                    id="gloss-language"
                    value={editing.languages[0] ?? ""}
                    onChange={(event) =>
                      setEditing({
                        ...editing,
                        languages: event.target.value
                          ? [event.target.value]
                          : [],
                      })
                    }
                  >
                    <option value="">Any language</option>
                    {languages.map((lang) => (
                      <option key={lang} value={lang}>
                        {languageName(lang)}
                      </option>
                    ))}
                  </select>
                  <label htmlFor="gloss-scope">Transcript scope</label>
                  <select
                    disabled={busy}
                    id="gloss-scope"
                    value={editing.document_ids.length ? "restricted" : "any"}
                    onChange={(event) =>
                      setEditing({
                        ...editing,
                        document_ids:
                          event.target.value === "restricted"
                            ? [...selected]
                            : [],
                      })
                    }
                  >
                    <option value="any">Any transcript</option>
                    <option
                      value="restricted"
                      disabled={
                        !selected.length && !editing.document_ids.length
                      }
                    >
                      Selected transcripts only
                    </option>
                  </select>
                  {editing.document_ids.length > 0 && (
                    <p>
                      Limited to {editing.document_ids.length} transcripts.{" "}
                      <button
                        className="quiet-button"
                        type="button"
                        disabled={busy || !selected.length}
                        onClick={() =>
                          setEditing({
                            ...editing,
                            document_ids: [...selected],
                          })
                        }
                      >
                        Use current selection
                      </button>
                    </p>
                  )}
                  <div className="corpus-actions">
                    <button
                      type="submit"
                      disabled={
                        busy || !editing.short.trim() || !editing.long.trim()
                      }
                    >
                      Save definition
                    </button>
                    <button
                      type="button"
                      className="quiet-button"
                      disabled={busy}
                      onClick={() => setEditing(null)}
                    >
                      Cancel
                    </button>
                    {snapshot.entries.some(
                      (entry) => entry.entry_id === editing.entry_id,
                    ) && (
                      <button
                        type="button"
                        disabled={busy}
                        className="quiet-button"
                        onClick={() => {
                          if (
                            window.confirm(
                              "Remove this definition from the current glossary? Earlier revisions are retained.",
                            )
                          )
                            void run(() =>
                              saveEntries(
                                snapshot.entries.filter(
                                  (entry) =>
                                    entry.entry_id !== editing.entry_id,
                                ),
                              ),
                            );
                        }}
                      >
                        Remove definition
                      </button>
                    )}
                  </div>
                </form>
              )}
            </>
          )}
          <h3>Explore selected transcripts</h3>
          <form
            className="corpus-editor"
            onSubmit={(event) => void analyze(event)}
          >
            <label htmlFor="corpus-analysis-language">
              Transcript language
            </label>
            <select
              disabled={busy}
              id="corpus-analysis-language"
              value={analysisLanguage}
              onChange={(event) => {
                setAnalysisLanguage(event.target.value);
                setReport(null);
                setOpened(null);
              }}
            >
              <option value="">All languages</option>
              {languages.map((lang) => (
                <option key={lang} value={lang}>
                  {languageName(lang)}
                </option>
              ))}
            </select>
            {method === "abbreviations" && (
              <label>
                <input
                  disabled={busy}
                  type="checkbox"
                  checked={useGlossary}
                  onChange={(event) => {
                    setUseGlossary(event.target.checked);
                    setReport(null);
                    setOpened(null);
                  }}
                />{" "}
                Include reviewed glossary
              </label>
            )}
            {method === "kwic" && (
              <>
                <label htmlFor="corpus-query">Phrase</label>
                <input
                  disabled={busy}
                  id="corpus-query"
                  required
                  value={query}
                  maxLength={512}
                  onChange={(event) => {
                    setQuery(event.target.value);
                    setReport(null);
                    setOpened(null);
                  }}
                />
              </>
            )}
            {method === "terms" && (
              <>
                <label htmlFor="corpus-ngram">Phrase length</label>
                <select
                  disabled={busy}
                  id="corpus-ngram"
                  value={ngram}
                  onChange={(event) => {
                    setNgram(Number(event.target.value));
                    setReport(null);
                    setOpened(null);
                  }}
                >
                  <option value={1}>One word</option>
                  <option value={2}>Two words</option>
                  <option value={3}>Three words</option>
                </select>
              </>
            )}
            {(method === "collocations" || method === "keyness") && (
              <>
                <p>
                  {method === "collocations"
                    ? "Ranks adjacent word pairs by association, not simply by how often they occur."
                    : "Compare word rates in the focus and reference recordings selected above. Language composition and repeated speakers can affect the ranking."}
                </p>
                <label htmlFor="corpus-support">Minimum combined occurrences</label>
                <input
                  id="corpus-support"
                  type="number"
                  min={method === "collocations" ? 2 : 1}
                  max={250000}
                  required
                  disabled={busy}
                  value={minSupport}
                  onChange={(event) => {
                    setMinSupport(Number(event.target.value));
                    setReport(null);
                    setOpened(null);
                  }}
                />
              </>
            )}
            <button
              type="submit"
              disabled={
                busy || !snapshot || !selected.length || editing !== null ||
                (method === "keyness" && !reference.length)
              }
            >
              Run analysis
            </button>
          </form>
          {report && (
            <div className="corpus-results">
              <p>
                {report.eligible_documents} transcripts · {report.total_matches}{" "}
                matches · {report.results.length} of {report.eligible_results}{" "}
                results
                {report.glossary_revision !== null
                  ? " · Glossary revision " + report.glossary_revision
                  : ""}
              </p>
              {method === "keyness" && (
                <p>{report.focus_token_count?.toLocaleString()} focus tokens · {report.reference_token_count?.toLocaleString()} reference tokens. Exploratory scores, not tests of speaker intent or causal significance.</p>
              )}
              <h4>
                {method === "abbreviations"
                  ? "Observed definitions (unconfirmed)"
                  : "Results"}
              </h4>
              {report.results.length === 0 && <p>No matching results.</p>}
              {report.results.map((row, index) => (
                <article key={index}>
                  <strong>
                    {row.key.join(method === "abbreviations" ? " — " : " ")}
                  </strong>
                  <p>
                    {row.count} occurrences · {row.document_count} transcripts
                  </p>
                  {row.collocation && (
                    <p>logDice {row.collocation.log_dice.toFixed(2)} · first word {row.collocation.left_frequency} · second word {row.collocation.right_frequency}</p>
                  )}
                  {row.keyness && (
                    <p>
                      More prevalent in {row.keyness.direction} · G² {row.keyness.likelihood_ratio.toFixed(2)} · smoothed log ratio {row.keyness.log_ratio.toFixed(2)}.
                      {" "}Focus: {row.keyness.focus_count} ({row.keyness.focus_per_1000.toFixed(2)} per 1,000); reference: {row.keyness.reference_count} ({row.keyness.reference_per_1000.toFixed(2)} per 1,000).
                    </p>
                  )}
                  {quote(
                    row.example,
                    row.keyness
                      ? row.keyness.focus_count
                        ? "Open focus evidence"
                        : "Open reference evidence"
                      : undefined,
                  )}
                  {row.reference_example &&
                    quote(row.reference_example, "Open reference evidence")}
                  {method === "abbreviations" && (
                    <button
                      type="button"
                      className="quiet-button"
                      disabled={
                        busy ||
                        editing !== null ||
                        !snapshot ||
                        snapshot.entries.length >= 512
                      }
                      onClick={() =>
                        startEditing({
                          ...blank(),
                          short: row.key[0] ?? "",
                          long: row.key[1] ?? "",
                          document_ids: [...selected],
                        })
                      }
                    >
                      Review as glossary definition
                    </button>
                  )}
                </article>
              ))}
              {method === "abbreviations" && (
                <>
                  <h4>Literal glossary mentions (possible meanings)</h4>
                  <p>
                    {report.glossary_total_mentions} occurrences ·{" "}
                    {report.glossary_mentions.length} of{" "}
                    {report.glossary_eligible_results} results
                  </p>
                  {report.glossary_mentions.map((row, index) => (
                    <article key={index}>
                      <strong>
                        {row.surface}
                        {row.ambiguous ? " · Multiple possible meanings" : ""}
                      </strong>
                      <ul>
                        {row.entry_ids.map((id) => (
                          <li key={id}>
                            {report.glossary_references.find(
                              (ref) => ref.entry_id === id,
                            )?.long ?? id}
                          </li>
                        ))}
                      </ul>
                      <p>
                        {row.count} occurrences · {row.document_count}{" "}
                        transcripts
                      </p>
                      {quote(row.example)}
                    </article>
                  ))}
                </>
              )}
            </div>
          )}
          {opened && (
            <EvidenceReader
              evidence={opened.evidence}
              exactSpan={opened.exact_span}
              resultLabel="Corpus observation"
              onClose={() => setOpened(null)}
              onCreateNote={async (body) => {
                await client.createResearchNote(opened.evidence, body);
                onResearchChanged();
              }}
            />
          )}
        </>
      )}
    </section>
  );
}
