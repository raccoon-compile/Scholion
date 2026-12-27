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
