import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/videoTrim.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } })
const { moveHandle, excerptLength, trimTime } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)

test("trim from either edge without losing the exact source boundary", () => {
  const length = excerptLength({ start_ms: 1651200, end_ms: 1706809 })
  const start = moveHandle(null, length, "start", 15)
  assert.deepEqual(start, { start_ms: 1500, end_ms: 55609 })
  const both = moveHandle(start, length, "end", 489)
  assert.equal(trimTime(both.end_ms - both.start_ms), "0:47.4")
  assert.deepEqual(moveHandle(both, length, "end", 557), start)
  assert.equal(moveHandle(start, length, "start", 0), null)
})

test("keep both handles from crossing, even on values between tenths", () => {
  const start = moveHandle(null, 1485, "start", 15)
  assert.deepEqual(start, { start_ms: 1300, end_ms: 1485 })
  assert.deepEqual(moveHandle(start, 1485, "end", 0), { start_ms: 1300, end_ms: 1400 })
  assert.equal(trimTime(59990), "1:00.0")
})
