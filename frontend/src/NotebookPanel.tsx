import { useState } from "react";

import type { DesktopClient, ResearchNoteResult } from "./api/desktop";
import { formatEvidenceTime } from "./format";
import {
  notebookRequest,
  type NotebookRevision,
  type NotebookSummary,
  type NotebookTemplate,
  type VerificationStatus,
} from "./notebookApi";
import "./notebook.css";

export function NotebookPanel({ client }: { client: DesktopClient }) {
  const [opened, setOpened] = useState(false);
  const [templates, setTemplates] = useState<NotebookTemplate[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [items, setItems] = useState<NotebookSummary[]>([]);
  const [history, setHistory] = useState<NotebookSummary[]>([]);
  const [notes, setNotes] = useState<ResearchNoteResult[]>([]);
  const [selected, setSelected] = useState<NotebookRevision | null>(null);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [noteId, setNoteId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [exported, setExported] = useState<string | null>(null);
  const [verified, setVerified] = useState<Record<string, VerificationStatus>>({});
  const dirty = title !== (selected?.title ?? "") || body !== (selected?.body ?? "");
  const template = templates.find((item) => item.template_id === templateId);
  const historical = selected !== null && selected.revision !== history[0]?.revision;

  function show(revision: NotebookRevision | null, revisions: NotebookSummary[]) {
    setSelected(revision);
    setTemplateId("");
    setHistory(revisions);
    setTitle(revision?.title ?? "");
    setBody(revision?.body ?? "");
    setVerified({});
    setExported(null);
  }

  async function run(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await task();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Notebook operation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function refresh() {
    const [list, overview, catalog] = await Promise.all([
      notebookRequest<NotebookSummary[]>("list"),
      client.researchOverview(),
      notebookRequest<NotebookTemplate[]>("templates"),
    ]);
    setItems(list);
    setTemplates(catalog);
    setNotes(overview.notes);
    setOpened(true);
  }

  async function load(id: string, revision?: number) {
    const [entry, versions] = await Promise.all([
      notebookRequest<NotebookRevision>("read", { notebook_id: id, ...(revision === undefined ? {} : { revision }) }),
      notebookRequest<NotebookSummary[]>("history", { notebook_id: id }),
    ]);
    show(entry, versions);
  }

  // A committed revision remains visible even if a subsequent refresh fails.
  async function accept(entry: NotebookRevision) {
    show(entry, [entry, ...history.filter((item) => item.notebook_id === entry.notebook_id && item.revision !== entry.revision)]);
    setItems((previous) => [entry, ...previous.filter((item) => item.notebook_id !== entry.notebook_id)]);
    await refresh();
  }

  async function save() {
    const entry = selected
      ? await notebookRequest<NotebookRevision>("save", {
          notebook_id: selected.notebook_id, expected_revision: selected.revision, title, body,
        })
      : await notebookRequest<NotebookRevision>("create", { title, body });
    await accept(entry);
  }

  async function cite() {
    const note = notes.find((item) => item.note_id === noteId);
    if (!selected || !note) return;
    await accept(await notebookRequest<NotebookRevision>("cite", {
      notebook_id: selected.notebook_id, expected_revision: selected.revision,
      note_id: note.note_id, expected_note_updated_at: note.updated_at,
    }));
    setNoteId("");
  }

  return (
    <section className="research-anchor-review notebook-panel" aria-labelledby="notebook-heading">
      <h2 id="notebook-heading">Research notebooks</h2>
      <p>Write standalone research notes and attach verified transcript evidence. Every save creates a revision.</p>
      <button type="button" disabled={busy} onClick={() => void run(refresh)}>{opened ? "Refresh notebooks and notes" : "Open notebooks"}</button>
      {error && <p role="alert">{error}</p>}
      {opened && (
        <>
          <div className="notebook-list">
            <button type="button" disabled={busy || dirty} onClick={() => show(null, [])}>New notebook</button>
            {items.map((item) => (
              <button type="button" key={item.notebook_id} disabled={busy || dirty}
                onClick={() => void run(() => load(item.notebook_id))}>
                {item.title} · revision {item.revision}
              </button>
            ))}
          </div>
          {selected && (
            <div>
              <label htmlFor="notebook-revision">Saved revision</label>
              <select id="notebook-revision" value={selected.revision} disabled={busy || dirty}
                onChange={(event) => void run(() => load(selected.notebook_id, Number(event.target.value)))}>
                {history.map((item) => <option key={item.revision} value={item.revision}>Revision {item.revision} — {item.saved_at}</option>)}
              </select>
              {historical && <p role="status">Historical revision — read only.</p>}
            </div>
          )}
          {!selected && (
            <div>
              <label htmlFor="notebook-template">Notebook template</label>
              <select id="notebook-template" value={templateId} disabled={busy || body !== ""}
                onChange={(event) => setTemplateId(event.target.value)}>
                <option value="">Blank notebook</option>
                {templates.map((item) => <option key={item.template_id} value={item.template_id}>{item.title}</option>)}
              </select>
              {template && <p>{template.description}</p>}
              <button type="button" disabled={busy || !template || body !== ""} onClick={() => {
                if (template && body === "") setBody(template.body);
              }}>Use template</button>
              {body !== "" && <p>Templates can only be applied to an empty notebook body.</p>}
            </div>
          )}
          <label htmlFor="notebook-title">Title</label>
          <input id="notebook-title" maxLength={200} value={title} disabled={busy || historical} onChange={(event) => setTitle(event.target.value)} />
          <label htmlFor="notebook-body">Notebook text</label>
          <textarea id="notebook-body" rows={10} maxLength={16000} value={body} disabled={busy || historical} onChange={(event) => setBody(event.target.value)} />
          <div className="notebook-list">
            <button type="button" disabled={busy || historical || !dirty || !title.trim()} onClick={() => void run(save)}>Save revision</button>
            <button type="button" disabled={busy || !dirty} onClick={() => show(selected, history)}>Discard unsaved changes</button>
          </div>
          {dirty && <p role="status">Unsaved changes. Save or discard before switching notebooks, revising evidence, or exporting.</p>}
          {selected && (
            <>
              {!historical && (
                <>
                  <label htmlFor="notebook-evidence-note">Attach evidence from a research note</label>
                  <select id="notebook-evidence-note" value={noteId} disabled={busy || dirty} onChange={(event) => setNoteId(event.target.value)}>
                    <option value="">Select an existing note</option>
                    {notes.map((note) => <option value={note.note_id} key={note.note_id}>{note.body.slice(0, 100)} — {formatEvidenceTime(note.start_seconds)}</option>)}
                  </select>
                  <button type="button" disabled={busy || dirty || !noteId} onClick={() => void run(cite)}>Attach verified evidence</button>
                </>
              )}
              <h3>Evidence references</h3>
              {selected.references.length === 0 && <p>No evidence references yet.</p>}
              {selected.references.map((ref) => (
                <article key={ref.reference_id} className="notebook-reference">
                  <p>{ref.document_id} · {formatEvidenceTime(ref.start_seconds)}–{formatEvidenceTime(ref.end_seconds)}</p>
                  <blockquote>{ref.segment_text}</blockquote>
                  <p>Stored complete segment text; the selected time range may be narrower.</p>
                  <details><summary>Evidence identity</summary>
                    <p>Canonical: {ref.canonical_sha256}</p><p>Source: {ref.source_sha256}</p><p>Segments: {ref.segment_ids.join(", ")}</p>
                  </details>
                  <button type="button" disabled={busy} onClick={() => void run(async () => {
                    const result = await notebookRequest<{ status: VerificationStatus }>("verify", {
                      notebook_id: selected.notebook_id, revision: selected.revision, reference_id: ref.reference_id,
                    });
                    setVerified((previous) => ({ ...previous, [ref.reference_id]: result.status }));
                  })}>Verify reference</button>
                  {verified[ref.reference_id] && <p role="status">{{
                    current_verified: "Current canonical evidence verified.",
                    historical_verified: "Earlier canonical evidence verified.",
                    unavailable_or_invalid: "Evidence unavailable or invalid. Stored text is not currently verified.",
                  }[verified[ref.reference_id] ?? "unavailable_or_invalid"]}</p>}
                </article>
              ))}
              <button type="button" disabled={busy || dirty} onClick={() => void run(async () => {
                const result = await notebookRequest<{ text: string }>("export", { notebook_id: selected.notebook_id, revision: selected.revision });
                setExported(result.text);
              })}>Prepare text export</button>
              {exported !== null && <>
                <p>Copy this publication text manually. It may contain sensitive research and is not a backup or anonymized export.</p>
                <label htmlFor="notebook-export">Text export</label>
                <textarea id="notebook-export" readOnly rows={12} value={exported} />
              </>}
            </>
          )}
        </>
      )}
    </section>
  );
}
