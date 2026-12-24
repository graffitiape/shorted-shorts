import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/clipSubtitleEdits.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } })
const { grammarEdits, uncheckedLines, selectedSubtitleEdits, subtitleEditError } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)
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

test("automatic grammar fixes use the selected cue IDs and reach the render request", () => {
  const lines = [{ id: "a", text: "Ne Vlore." }, { id: "b", text: "Ata eshte këtu." }]
  const changes = [{ index: 1, text: "Ata janë këtu." }, { index: 0, text: "Në Vlorë." }]
  const edits = grammarEdits(lines, uncheckedLines(lines, {}, {}), changes, 4000)
  assert.deepEqual(selectedSubtitleEdits(lines, edits), [
    { segment_id: "a", text: "Në Vlorë." }, { segment_id: "b", text: "Ata janë këtu." },
  ])
  assert.equal(lines[0].text, "Ne Vlore.")
})

test("expanding a cut only fixes new lines, preserving manual, inherited and restored text", () => {
  const lines = [...selected, { id: "three", text: "Saved", clip_edited: true }, { id: "four", text: "New" }]
  const pending = uncheckedLines(lines, { one: "Manual" }, { two: "Original two." })
  const edits = grammarEdits(lines, pending, lines.map((_, index) => ({ index, text: "Fix." })), 80)
  assert.deepEqual(edits, { four: "Fix." })
  assert.equal(uncheckedLines(selected, { one: "" }, { two: "Original two." }).size, 0)
  assert.ok(uncheckedLines(selected, {}, { two: "Previous transcript" }).has("two"))
})

test("invalid or too-long automatic replacements do not discard valid post corrections", () => {
  const edits = grammarEdits(selected, uncheckedLines(selected, {}, {}), [
    { index: 1, text: "x".repeat(81) }, { index: 0, text: "Fixed" },
    { index: 1, text: " " }, { index: 2, text: "Unexpected" },
  ], 80)
  assert.deepEqual(edits, { one: "Fixed" })
})
