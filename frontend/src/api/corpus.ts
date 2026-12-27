import type { WorkspaceEvidenceResult } from "./desktop";
import { invokeNativeProtocol } from "./nativeProtocol";

export interface CorpusDocument {
  document_id: string;
  name: string;
  language: string | null;
}
export interface GlossaryEntry {
  entry_id: string;
  short: string;
  long: string;
  aliases: string[];
  languages: string[];
  document_ids: string[];
}
export interface GlossarySnapshot {
  revision: number;
  entries: GlossaryEntry[];
  sha256: string | null;
}
export interface CorpusSpan {
  anchor: {
    document_id: string;
    canonical_sha256: string;
    segment_ids: string[];
    start_seconds: number;
    end_seconds: number;
  };
  start: number;
  end: number;
  left: string;
  surface: string;
  right: string;
}
export interface CollocationStatistics {
  left_frequency: number;
  right_frequency: number;
  log_dice: number;
}
export interface KeynessStatistics {
  focus_count: number;
  reference_count: number;
  focus_per_1000: number;
  reference_per_1000: number;
  likelihood_ratio: number;
  log_ratio: number;
  direction: "focus" | "reference" | "equal";
}
export interface CorpusObservation {
  key: string[];
  count: number;
  document_count: number;
  example: CorpusSpan;
  rule: string | null;
  normalized_per_1000: number | null;
  collocation: CollocationStatistics | null;
  keyness: KeynessStatistics | null;
  reference_example: CorpusSpan | null;
}
export interface GlossaryMention {
  surface: string;
  entry_ids: string[];
  count: number;
  document_count: number;
  example: CorpusSpan;
  ambiguous: boolean;
}
export type CorpusMethod = "terms" | "kwic" | "abbreviations" | "collocations" | "keyness";
export interface CorpusRequest {
  document_ids: string[];
  method: CorpusMethod;
  languages: string[];
  query: string;
  ngram: number;
  glossary_revision: number | null;
  reference_document_ids?: string[];
  min_support?: number;
}
export interface CorpusReport {
  method_version: string;
  focus_token_count: number | null;
  reference_token_count: number | null;
  corpus_fingerprint: string;
  eligible_documents: number;
  total_matches: number;
  eligible_results: number;
  results: CorpusObservation[];
  glossary_mentions: GlossaryMention[];
  glossary_references: Pick<GlossaryEntry, "entry_id" | "short" | "long">[];
  glossary_total_mentions: number;
  glossary_eligible_results: number;
  glossary_revision: number | null;
}
export interface ExactSpan {
  segment_id: string;
  before: string;
  surface: string;
  after: string;
}
export interface OpenCorpusEvidence {
  evidence: WorkspaceEvidenceResult;
  exact_span: ExactSpan;
}

const messages = {
  invalid: "Invalid corpus response",
  incompatible: "Incompatible corpus response",
  failure: "Scholion could not complete corpus analysis",
};
function request<T>(
  method: string,
  params: Record<string, unknown>,
): Promise<T> {
  return invokeNativeProtocol<T>(
    "desktop_request",
    "workspace.corpus." + method,
    params,
    messages,
  );
}

export const corpusClient = {
  documents: (offset: number, query: string) =>
    request<{ documents: CorpusDocument[]; total: number }>("documents", {
      offset,
      query,
    }),
  glossary: () => request<GlossarySnapshot>("glossary.read", {}),
  save: (revision: number, entries: GlossaryEntry[]) =>
    request<GlossarySnapshot>("glossary.save", {
      expected_revision: revision,
      entries,
    }),
  analyze: (input: CorpusRequest) =>
    request<CorpusReport>("analyze", { ...input }),
  open: (span: CorpusSpan) =>
    request<OpenCorpusEvidence>("open", {
      document_id: span.anchor.document_id,
      canonical_sha256: span.anchor.canonical_sha256,
      segment_id: span.anchor.segment_ids[0],
      start: span.start,
      end: span.end,
      surface: span.surface,
      left: span.left,
      right: span.right,
    }),
};
