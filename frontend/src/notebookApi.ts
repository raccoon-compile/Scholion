import { invokeNativeProtocol } from "./api/nativeProtocol";

export interface NotebookTemplate {
  template_id: string;
  title: string;
  description: string;
  body: string;
}

export interface NotebookSummary {
  notebook_id: string;
  revision: number;
  title: string;
  saved_at: string;
}

export interface NotebookReference {
  reference_id: string;
  document_id: string;
  canonical_sha256: string;
  source_sha256: string;
  segment_ids: string[];
  start_seconds: number;
  end_seconds: number;
  segment_text: string;
}

export interface NotebookRevision extends NotebookSummary {
  body: string;
  references: NotebookReference[];
}

export type VerificationStatus =
  | "current_verified"
  | "historical_verified"
  | "unavailable_or_invalid";

export function notebookRequest<T>(
  action: "templates" | "list" | "create" | "read" | "history" | "save" | "cite" | "verify" | "export",
  params: Record<string, unknown> = {},
): Promise<T> {
  return invokeNativeProtocol<T>(
    "desktop_request",
    `workspace.research.notebook.${action}`,
    params,
    {
      invalid: "Invalid notebook response.",
      incompatible: "Incompatible notebook protocol.",
      failure: "Notebook operation failed.",
    },
  );
}
