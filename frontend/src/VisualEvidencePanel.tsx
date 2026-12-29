import { useState } from "react";
import { readVisualEvidence, type VisualEvidenceResult } from "./api/visualEvidence";
import { formatEvidenceTime } from "./format";

export function VisualEvidencePanel({ documentId, canonicalSha256, seconds }: {
  documentId: string;
  canonicalSha256: string;
  seconds: number;
}) {
  const [result, setResult] = useState<{ position: number; value: VisualEvidenceResult } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const value = await readVisualEvidence(documentId, canonicalSha256, seconds);
      setResult({ position: seconds, value });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Visual context is unavailable.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="visual-evidence-panel" aria-label="Sampled video context">
      <div className="context-help-actions">
        <h3>Sampled video context</h3>
        <button type="button" className="quiet-button" disabled={loading} onClick={() => void load()}>
          {loading ? "Checking visual context…" : "Show sampled frame"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {result?.value.status === "not_built" && (
        <p role="status">No sampled visual context has been built for this transcript. For a supported video, use the library visual build command.</p>
      )}
      {result?.value.status === "outside_coverage" && (
        <p role="status">No retained visual context covers {formatEvidenceTime(result.position)}. Sampling is bounded and can miss brief changes.</p>
      )}
      {result?.value.status === "available" && (
        <figure>
          <img src={`data:image/png;base64,${result.value.png_base64}`} alt={`Sampled recording frame at ${formatEvidenceTime(result.value.timestamp_seconds)}`} />
          <figcaption>
            Retained sample at {formatEvidenceTime(result.value.timestamp_seconds)} for requested position {formatEvidenceTime(result.position)}. This is sampled context, not proof of the exact image visible at the requested time.
            {result.value.capped && " The retained-frame limit was reached."}
          </figcaption>
        </figure>
      )}
    </section>
  );
}
