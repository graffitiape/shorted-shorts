import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/clipSubtitleEdits.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } })
const { selectedSubtitleEdits, subtitleEditError } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)
const selected = [{ id: "one", text: "Original one." }, { id: "two", text: "Original two." }]

test("only corrections inside the final range are sent", () => {
  const edits = { one: "  Corrected one.  ", outside: "Keep this draft if reselected." }
  assert.deepEqual(selectedSubtitleEdits(selected, edits), [{ segment_id: "one", text: "Corrected one." }])
  assert.equal(edits.outside, "Keep this draft if reselected.")
})

test("restoring original text removes the correction", () => {
  assert.deepEqual(selectedSubtitleEdits(selected, { one: "Original one.", two: " Original two. " }), [])
})

test("blank or oversized selected corrections block rendering but excluded drafts do not", () => {
  assert.ok(subtitleEditError(selected, { one: " " }))
  assert.ok(subtitleEditError(selected, { two: "a".repeat(4001) }))
  assert.equal(subtitleEditError(selected, { outside: "" }), null)
  assert.equal(subtitleEditError(selected, { one: "Fixed." }), null)
})
