import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import type { GlossaryEntry, GlossarySnapshot } from "../src/api/corpus";

test("researchers enter Unicode and punctuated acronyms through a form, with no JSON", async ({
  page,
}) => {
  await page.addInitScript(() => {
    let snapshot: GlossarySnapshot = { revision: 0, entries: [], sha256: null };
    const anchor = {
      document_id: "doc-1",
      canonical_sha256: "a".repeat(64),
      segment_ids: ["s1"],
      start_seconds: 5,
      end_seconds: 7,
    };
    const example = {
      anchor,
      start: 2,
      end: 5,
      left: "🎙 ",
      surface: "R&D",
      right: " was discussed.",
    };
    Object.defineProperty(window, "__TAURI_INTERNALS__", {
      value: {
        async invoke(
          command: string,
          args: {
            request: {
              method: string;
              request_id: string;
              params: Record<string, unknown>;
            };
          },
        ) {
          if (command !== "desktop_request") throw Error("Unexpected command");
          const { method, request_id, params } = args.request;
          let result: unknown;
          switch (method) {
            case "workspace.corpus.documents":
              result = {
                documents: [
                  { document_id: "doc-1", name: "Lecture.wav", language: "en" },
                ],
                total: 1,
              };
              break;
            case "workspace.corpus.glossary.read":
              result = snapshot;
              break;
            case "workspace.corpus.glossary.save":
              if (params.expected_revision !== snapshot.revision)
                throw Error("Stale glossary");
              snapshot = {
                revision: snapshot.revision + 1,
                entries: params.entries as GlossaryEntry[],
                sha256: "b".repeat(64),
              };
              result = snapshot;
              break;
            case "workspace.corpus.analyze": {
              if (
                params.glossary_revision !== snapshot.revision ||
                JSON.stringify(params.document_ids) !== '["doc-1"]'
              )
                throw Error("Wrong analysis scope");
              const entries = snapshot.entries.filter(
                (entry) => entry.short === "R&D",
              );
              result = {
                eligible_documents: 1,
                total_matches: 0,
                eligible_results: 0,
                results: [],
                glossary_revision: snapshot.revision,
                glossary_total_mentions: 1,
                glossary_eligible_results: 1,
                glossary_mentions: [
                  {
                    surface: "R&D",
                    count: 1,
                    document_count: 1,
                    example,
                    entry_ids: entries.map((entry) => entry.entry_id),
                    ambiguous: entries.length > 1,
                  },
                ],
                glossary_references: entries,
              };
              break;
            }
            case "workspace.corpus.open":
              if (
                params.start !== 2 ||
                params.surface !== "R&D" ||
                params.canonical_sha256 !== anchor.canonical_sha256
              )
                throw Error("Wrong evidence coordinates");
              result = {
                exact_span: {
                  segment_id: "s1",
                  before: "🎙 ",
                  surface: "R&D",
                  after: " was discussed.",
                },
                evidence: {
                  ...anchor,
                  source_sha256: "c".repeat(64),
                  seek_seconds: 5,
                  text: "🎙 R&D was discussed.",
                  languages: ["en"],
                  speakers: [],
                  matched_words: [],
                  note_count: 0,
                  tags: [],
                  collections: [],
                  context_segments: [
                    {
                      segment_id: "s1",
                      text: "🎙 R&D was discussed.",
                      start_seconds: 5,
                      end_seconds: 7,
                      speaker_refs: [],
                      words: [],
                      is_result_segment: true,
                      lexical_match: false,
                    },
                  ],
                },
              };
              break;
            default:
              throw Error("Unexpected corpus method");
          }
          return {
            protocol_version: 1,
            request_id,
            ok: true,
            result,
            error: null,
          };
        },
      },
    });
  });
  await page.goto("/?e2e=1");
  await page.getByRole("button", { name: "Research", exact: true }).click();
  const panel = page.getByRole("region", {
    name: "Corpus analysis and glossary",
  });
  await panel.getByRole("button", { name: "Open corpus tools" }).click();
  await panel.getByLabel(/Lecture.wav/).check();
  await panel.getByRole("button", { name: "Add definition" }).click();
  await panel.getByLabel("Abbreviation or short form").fill("R&D");
  await panel.getByLabel("Full meaning").fill("Research and development");
  await panel.getByLabel("Other spellings").fill("R & D\nR.D.");
  await panel.getByLabel("Language", { exact: true }).selectOption("en");
  await panel.getByLabel("Transcript scope").selectOption("restricted");
  await expect(
    panel.getByRole("button", { name: "Run analysis" }),
  ).toBeDisabled();
  const accessibility = await new AxeBuilder({ page })
    .include(".corpus-panel")
    .analyze();
  expect(accessibility.violations).toEqual([]);
  await panel.getByRole("button", { name: "Save definition" }).click();
  await expect(panel.getByText("Glossary saved locally.")).toBeVisible();
  await panel.getByRole("button", { name: "Add definition" }).click();
  await panel.getByLabel("Abbreviation or short form").fill("एआई");
  await panel.getByLabel("Full meaning").fill("कृत्रिम बुद्धिमत्ता");
  await panel.getByRole("button", { name: "Save definition" }).click();
  await expect(panel.getByRole("button", { name: "Edit एआई" })).toBeVisible();
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.getByRole("button", { name: "Research", exact: true }).click();
  await panel.getByRole("button", { name: "Open corpus tools" }).click();
  await expect(panel.getByRole("button", { name: "Edit R&D" })).toBeVisible();
  await expect(panel.getByRole("button", { name: "Edit एआई" })).toBeVisible();
  await panel.getByLabel(/Lecture.wav/).check();
  await panel.getByRole("button", { name: "Run analysis" }).click();
  await expect(
    panel.getByText("Glossary revision 2", { exact: false }),
  ).toBeVisible();
  await expect(
    panel.getByRole("heading", {
      name: "Literal glossary mentions (possible meanings)",
    }),
  ).toBeVisible();
  await panel.getByRole("button", { name: "Open evidence · 0:05" }).click();
  const reader = panel.getByRole("complementary", { name: "Evidence reader" });
  await expect(reader.locator("mark")).toHaveText("R&D");
  await expect(
    reader.getByText("🎙 R&D was discussed.", { exact: true }),
  ).toBeVisible();
});

test("statistical corpus tools select disjoint groups and show evidence from both", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const makeSpan = (id: string) => ({
      anchor: {
        document_id: id,
        canonical_sha256: id === "focus" ? "a".repeat(64) : "b".repeat(64),
        segment_ids: ["s1"],
        start_seconds: 1,
        end_seconds: 2,
      },
      start: 0,
      end: 4,
      surface: "Risk",
      left: "",
      right: id === "focus" ? " appetite" : " workload",
    });
    const baseReport = {
      method_version: "corpus-statistics-v1",
      corpus_fingerprint: "c".repeat(64),
      eligible_documents: 2,
      total_matches: 5,
      eligible_results: 1,
      glossary_mentions: [],
      glossary_references: [],
      glossary_total_mentions: 0,
      glossary_eligible_results: 0,
      glossary_revision: null,
    };
    Object.defineProperty(window, "__TAURI_INTERNALS__", {
      value: {
        async invoke(
          command: string,
          args: {
            request: {
              method: string;
              request_id: string;
              params: Record<string, unknown>;
            };
          },
        ) {
          if (command !== "desktop_request") throw Error("Unexpected command");
          const { method, request_id, params } = args.request;
          let result: unknown;
          if (method === "workspace.corpus.documents") {
            result = {
              documents: [
                { document_id: "focus", name: "Management.wav", language: "en" },
                { document_id: "ref", name: "Frontline.wav", language: "en" },
              ],
              total: 2,
            };
          } else if (method === "workspace.corpus.glossary.read") {
            result = { revision: 0, entries: [], sha256: null };
          } else if (method === "workspace.corpus.analyze") {
            if (JSON.stringify(params.document_ids) !== '["focus"]')
              throw Error("Wrong focus scope");
            if (params.method === "keyness") {
              if (
                JSON.stringify(params.reference_document_ids) !== '["ref"]' ||
                params.min_support !== 2 ||
                JSON.stringify(params.languages) !== '["en"]'
              )
                throw Error("Wrong reference scope or settings");
              result = {
                ...baseReport,
                focus_token_count: 10,
                reference_token_count: 20,
                results: [
                  {
                    key: ["risk"],
                    count: 5,
                    document_count: 2,
                    example: makeSpan("focus"),
                    reference_example: makeSpan("ref"),
                    keyness: {
                      focus_count: 4,
                      reference_count: 1,
                      focus_per_1000: 400,
                      reference_per_1000: 50,
                      likelihood_ratio: 5.7,
                      log_ratio: 2.5,
                      direction: "focus",
                    },
                  },
                ],
              };
            } else if (params.method === "collocations") {
              if (
                JSON.stringify(params.reference_document_ids) !== "[]" ||
                params.min_support !== 3
              )
                throw Error("Wrong collocation scope or settings");
              result = {
                ...baseReport,
                eligible_documents: 1,
                results: [
                  {
                    key: ["risk", "appetite"],
                    count: 3,
                    document_count: 1,
                    example: makeSpan("focus"),
                    collocation: {
                      left_frequency: 4,
                      right_frequency: 3,
                      log_dice: 13.78,
                    },
                  },
                ],
              };
            } else throw Error("Unexpected analysis method");
          } else if (method === "workspace.corpus.open") {
            const id = String(params.document_id);
            const span = makeSpan(id);
            if (
              params.canonical_sha256 !== span.anchor.canonical_sha256 ||
              params.surface !== span.surface || params.right !== span.right
            )
              throw Error("Wrong evidence generation");
            result = {
              exact_span: {
                segment_id: "s1",
                before: "",
                surface: "Risk",
                after: span.right,
              },
              evidence: {
                ...span.anchor,
                source_sha256: "d".repeat(64),
                seek_seconds: 1,
                text: "Risk" + span.right,
                languages: ["en"],
                speakers: [],
                matched_words: [],
                note_count: 0,
                tags: [],
                collections: [],
                context_segments: [
                  {
                    segment_id: "s1",
                    text: "Risk" + span.right,
                    start_seconds: 1,
                    end_seconds: 2,
                    speaker_refs: [],
                    words: [],
                    is_result_segment: true,
                    lexical_match: false,
                  },
                ],
              },
            };
          } else throw Error("Unexpected corpus method");
          return {
            protocol_version: 1,
            request_id,
            ok: true,
            result,
            error: null,
          };
        },
      },
    });
  });
  await page.goto("/?e2e=1");
  await page.getByRole("button", { name: "Research", exact: true }).click();
  const panel = page.getByRole("region", {
    name: "Corpus analysis and glossary",
  });
  await panel.getByRole("button", { name: "Open corpus tools" }).click();
  await panel.getByLabel("Analysis", { exact: true }).selectOption("keyness");
  await panel.getByLabel(/Focus: Management.wav/).check();
  await expect(panel.getByLabel("Reference: Management.wav")).toBeDisabled();
  await expect(panel.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  await panel.getByLabel("Reference: Frontline.wav").check();
  await expect(panel.getByLabel(/Focus: Frontline.wav/)).toBeDisabled();
  await panel.getByLabel("Transcript language").selectOption("en");
  await panel.getByRole("button", { name: "Run analysis" }).click();
  await expect(panel.getByText(/10 focus tokens · 20 reference tokens/)).toBeVisible();
  await expect(panel.getByText(/G² 5.70/)).toBeVisible();
  await expect(panel.getByText(/Focus: 4 \(400.00 per 1,000\); reference: 1/)).toBeVisible();
  await panel.getByRole("button", { name: /Open focus evidence/ }).click();
  const reader = panel.getByRole("complementary", { name: "Evidence reader" });
  await expect(reader.locator("mark")).toHaveText("Risk");
  await expect(reader.getByText("Risk appetite", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: /Open reference evidence/ }).click();
  await expect(reader.locator("mark")).toHaveText("Risk");
  await expect(reader.getByText("Risk workload", { exact: true })).toBeVisible();
  const accessibility = await new AxeBuilder({ page })
    .include(".corpus-panel")
    .analyze();
  expect(accessibility.violations).toEqual([]);
  await panel.getByLabel("Analysis", { exact: true }).selectOption("collocations");
  await expect(panel.getByLabel("Reference: Frontline.wav")).toHaveCount(0);
  await panel.getByLabel("Minimum combined occurrences").fill("3");
  await panel.getByRole("button", { name: "Run analysis" }).click();
  await expect(panel.getByText(/logDice 13.78/)).toBeVisible();
  await expect(panel.getByText(/first word 4 · second word 3/)).toBeVisible();
});
