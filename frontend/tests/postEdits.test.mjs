import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/postEdits.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } })
const { applyTextChanges, editInput, previousText } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)

const draft = {
  editorial_style: "human",
  caption: "Caption",
  format: "portrait",
  pages: [
    { headline: "Cover", body: "", image_key: "original", focus: 44 },
    { headline: "Page two", body: "Old", theme: "light", image_key: "local", credit: "Source" },
  ],
}

test("prompt editing sends the current text with one-based page numbers and no media", () => {
  assert.deepEqual(editInput(draft, 1, "page", "  Translate  "), {
    editorial_style: "human", page: 2, scope: "page", prompt: "Translate", caption: "Caption",
    pages: [{ headline: "Cover", body: "" }, { headline: "", body: "Old" }],
  })
})

test("applying selected suggestions preserves other text and visual settings, including the undo snapshot", () => {
  const change = { page: 2, field: "body", value: "Updated" }
  assert.equal(previousText(draft, change), "Old")
  const next = applyTextChanges(draft, [change])
  assert.deepEqual(next.pages[0], draft.pages[0])
  assert.deepEqual(next.pages[1], { ...draft.pages[1], body: "Updated" })
  assert.equal(next.caption, "Caption")
  assert.equal(next.format, "portrait")
  assert.equal(next.editorial_style, "human")
  assert.equal(draft.pages[1].body, "Old")
})

test("the caption can be edited independently or with page text", () => {
  const caption = { page: 0, field: "caption", value: "New" }
  assert.equal(previousText(draft, caption), "Caption")
  assert.deepEqual(applyTextChanges(draft, [caption]), { ...draft, caption: "New" })
  const next = applyTextChanges(draft, [caption, { page: 2, field: "body", value: "" }])
  assert.equal(next.pages[1].body, "")
  assert.equal(next.caption, "New")
})

test("new pages append without reusing the cover image or overwriting the shared caption", () => {
  const cover = { ...draft.pages[0], stamp: "2026-12-22", theme: "dark", frame_seconds: 4, show_image: true }
  const before = { ...draft, pages: [cover] }
  const additions = Array.from({ length: 4 }, (_, i) => ({ body: "Context " + (i + 2) }))
  const next = applyTextChanges(before, [], additions)
  assert.equal(next.pages.length, 5)
  assert.equal(before.pages.length, 1)
  assert.deepEqual(next.pages[0], cover)
  assert.equal(next.caption, before.caption)
  assert.equal(next.format, before.format)
  assert.deepEqual(next.pages.slice(1).map(p => p.body), additions.map(p => p.body))
  for (const page of next.pages.slice(1)) {
    assert.equal(page.headline, "")
    assert.equal(page.credit, "")
    assert.equal(page.stamp, null)
    assert.equal(page.theme, cover.theme)
    assert.equal(page.image_key, null)
    assert.equal(page.frame_seconds, null)
    assert.equal(page.show_image, false)
  }
})
