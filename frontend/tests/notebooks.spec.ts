import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import type { NotebookRevision } from "../src/notebookApi";

test("notebooks preserve drafts and historical evidence revisions across desktop requests", async ({ page }) => {
  await page.addInitScript(() => {
    const revisions: NotebookRevision[] = [];
    const initial = {
      notebook_id: "notebook-1",
      revision: 1,
      title: "",
      body: "",
      saved_at: "2026-12-21T00:00:00Z",
      references: [],
    };
    Object.defineProperty(window, "__TAURI_INTERNALS__", {
      value: {
        async invoke(command: string, args: { request: { method: string; request_id: string; params: Record<string, unknown> } }) {
          if (command !== "desktop_request") throw Error("Unexpected native command");
          const { method, request_id, params } = args.request;
          const action = method.split(".").at(-1);
          const head = revisions.at(-1);
          let result: unknown;
          switch (action) {
            case "templates": result = [{ template_id: "field-diary", title: "Field diary", description: "Record observations.", body: "# Observations\n" }]; break;
            case "list": result = head ? [head] : []; break;
            case "history": result = [...revisions].reverse(); break;
            case "read": result = params.revision ? revisions[Number(params.revision) - 1] : head; break;
            case "create":
              result = { ...initial, title: String(params.title), body: String(params.body) };
              revisions.push(result as NotebookRevision);
              break;
            case "save":
              if (!head || params.expected_revision !== head.revision) throw Error("Stale revision");
              result = { ...head, revision: head.revision + 1, title: String(params.title), body: String(params.body) };
              revisions.push(result as NotebookRevision);
              break;
            case "cite":
              if (!head || params.expected_revision !== head.revision || !params.note_id || !params.expected_note_updated_at) throw Error("Stale evidence");
              result = { ...head, revision: head.revision + 1, references: [{
                reference_id: "ref-1", document_id: "doc-1",
                canonical_sha256: "a".repeat(64), source_sha256: "b".repeat(64),
                segment_ids: ["segment-1"], start_seconds: 10, end_seconds: 15,
                segment_text: "Verified testimony.",
              }] };
              revisions.push(result as NotebookRevision);
              break;
            case "verify": result = { status: "historical_verified" }; break;
            case "export": result = { text: "Journal\nVerified testimony.\nhistorical_verified" }; break;
            default: throw Error("Unexpected notebook method");
          }
          return { protocol_version: 1, request_id, ok: true, result, error: null };
        },
      },
    });
  });
  await page.goto("/?e2e=1");
  await page.getByRole("button", { name: "Research", exact: true }).click();
  const panel = page.getByRole("region", { name: "Research notebooks" });
  await panel.getByRole("button", { name: "Open notebooks" }).click();
  await panel.getByLabel("Title", { exact: true }).fill("Journal");
  await panel.getByLabel("Notebook template").selectOption("field-diary");
  await panel.getByRole("button", { name: "Use template" }).click();
  await expect(panel.getByLabel("Notebook text")).toHaveValue("# Observations\n");
  await expect(panel.getByRole("button", { name: "Use template" })).toBeDisabled();
  await expect(panel.getByLabel("Notebook template")).toBeDisabled();
  await panel.getByLabel("Notebook text").fill("Initial observation");
  await expect(panel.getByRole("button", { name: "Use template" })).toBeDisabled();
  await expect(panel.getByRole("button", { name: "New notebook" })).toBeDisabled();
  await panel.getByRole("button", { name: "Save revision" }).click();
  await expect(panel.getByRole("button", { name: "Journal · revision 1" })).toBeVisible();
  await expect(panel.getByLabel("Notebook template")).toHaveCount(0);
  await panel.getByLabel("Notebook text").fill("Revised observation");
  await expect(panel.getByRole("button", { name: "Prepare text export" })).toBeDisabled();
  await panel.getByRole("button", { name: "Save revision" }).click();
  const noteSelect = panel.getByLabel("Attach evidence from a research note");
  await noteSelect.selectOption({ index: 1 });
  await panel.getByRole("button", { name: "Attach verified evidence" }).click();
  await expect(panel.getByText("Verified testimony.", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "Verify reference" }).click();
  await expect(panel.getByText("Earlier canonical evidence verified.")).toBeVisible();
  await panel.getByRole("button", { name: "Prepare text export" }).click();
  await expect(panel.getByLabel("Text export")).toHaveValue(/historical_verified/);
  await panel.getByLabel("Saved revision").selectOption("1");
  await expect(panel.getByLabel("Notebook text")).toHaveValue("Initial observation");
  await expect(panel.getByLabel("Notebook text")).toBeDisabled();
  await expect(panel.getByText("Verified testimony.", { exact: true })).toHaveCount(0);
  const results = await new AxeBuilder({ page }).analyze();
  expect(results.violations).toEqual([]);
});
