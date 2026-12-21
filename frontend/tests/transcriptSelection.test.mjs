import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/transcriptSelection.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } })
const { prepareTranscript, segmentsInRange, toggleTranscriptSegment, secondsToMilliseconds, clipRangeError } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)
const cue = (id, start_ms, end_ms) => ({ id, start_ms, end_ms, segment_index: Number(id), text: `Line ${id}` })
const segments = [cue("0", 1234, 10000), cue("1", 10000, 20000), cue("2", 20000, 30000), cue("3", 35000, 45678)]
const empty = { startMs: null, endMs: null }

test("rolling captions match rendering boundaries without changing source data", () => {
  const input = [cue("2", 5000, 9000), cue("0", 1000, 6000), cue("1", 3000, 8000)]
  const original = structuredClone(input)
  assert.deepEqual(prepareTranscript(input).map(({ start_ms, end_ms }) => [start_ms, end_ms]), [[1000, 3000], [3000, 5000], [5000, 9000]])
  assert.deepEqual(input, original)
  assert.deepEqual(prepareTranscript([cue("0", 0, 2000), cue("1", 0, 4000), cue("2", 4000, 4000)]).map(({ id }) => id), ["1"])
})

test("checking endpoints includes every intervening line and preserves milliseconds", () => {
  const first = toggleTranscriptSegment(segments, empty, "0")
  const range = toggleTranscriptSegment(segments, first, "3")
  assert.deepEqual(range, { startMs: 1234, endMs: 45678 })
  assert.deepEqual(segmentsInRange(segments, range).map(({ id }) => id), ["0", "1", "2", "3"])
  assert.deepEqual(toggleTranscriptSegment(segments, toggleTranscriptSegment(segments, empty, "3"), "0"), range)
})

test("unchecking either edge trims the range; the last remaining line clears it", () => {
  const range = { startMs: 1234, endMs: 45678 }
  assert.deepEqual(toggleTranscriptSegment(segments, range, "0"), { startMs: 10000, endMs: 45678 })
  assert.deepEqual(toggleTranscriptSegment(segments, range, "3"), { startMs: 1234, endMs: 30000 })
  assert.deepEqual(toggleTranscriptSegment(segments, { startMs: 10000, endMs: 20000 }, "1"), empty)
  assert.deepEqual(toggleTranscriptSegment(segments, range, "1"), range)
})

test("time edits include partial edge cues without adding a cue at the exact end", () => {
  assert.deepEqual(segmentsInRange(segments, { startMs: 5000, endMs: 20000 }).map(({ id }) => id), ["0", "1"])
  assert.deepEqual(segmentsInRange(segments, { startMs: 20000, endMs: 5000 }), [])
  assert.deepEqual(segmentsInRange(segments, empty), [])
})

test("selection uses the full transcript even when the matching endpoints are separated", () => {
  const range = toggleTranscriptSegment(segments, { startMs: 35000, endMs: 45678 }, "0")
  assert.equal(segmentsInRange(segments, range).length, 4)
  assert.deepEqual(toggleTranscriptSegment(segments, range, "missing"), range)
})

test("numeric inputs retain millisecond precision and distinguish blank from zero", () => {
  assert.equal(secondsToMilliseconds("1.234"), 1234)
  assert.equal(secondsToMilliseconds("45.678"), 45678)
  assert.equal(secondsToMilliseconds("0"), 0)
  for (const value of ["", " ", "no", "Infinity"]) assert.equal(secondsToMilliseconds(value), null)
})

test("duration validation prevents missing, reversed, negative, short, and long clips", () => {
  for (const range of [empty, { startMs: -1, endMs: 20000 }, { startMs: 20000, endMs: 10000 }, { startMs: 0, endMs: 14999 }, { startMs: 0, endMs: 90001 }]) assert.ok(clipRangeError(range))
  assert.equal(clipRangeError({ startMs: 1234, endMs: 16234 }), null)
  assert.equal(clipRangeError({ startMs: 1234, endMs: 91234 }), null)
})
