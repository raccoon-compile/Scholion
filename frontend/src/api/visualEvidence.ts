import { invokeNativeProtocol } from "./nativeProtocol";

export type VisualEvidenceResult =
  | { status: "not_built" }
  | {
      status: "outside_coverage";
      coverage_until_seconds: number;
      sample_interval_seconds: number;
      capped: boolean;
    }
  | {
      status: "available";
      coverage_until_seconds: number;
      sample_interval_seconds: number;
      capped: boolean;
      timestamp_seconds: number;
      png_base64: string;
      png_sha256: string;
      video_stream_index: number;
    };

export async function readVisualEvidence(
  documentId: string,
  canonicalSha256: string,
  seconds: number,
): Promise<VisualEvidenceResult> {
  const params = new URLSearchParams(window.location.search);
  if (params.get("e2e") === "1") {
    if (params.get("visual") === "available") {
      return {
        status: "available", timestamp_seconds: Math.floor(seconds),
        sample_interval_seconds: 1, coverage_until_seconds: seconds + 5, capped: false,
        png_base64: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII=",
        png_sha256: "a".repeat(64), video_stream_index: 0,
      };
    }
    return { status: "not_built" };
  }
  return invokeNativeProtocol<VisualEvidenceResult>(
    "desktop_request",
    "workspace.research.visual.at",
    { document_id: documentId, canonical_sha256: canonicalSha256, seconds },
    {
      invalid: "Visual evidence response was invalid",
      incompatible: "Visual evidence response was incompatible",
      failure: "Scholion could not load visual evidence",
    },
  );
}
