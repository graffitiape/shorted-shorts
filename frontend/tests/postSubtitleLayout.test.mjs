import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import ts from "typescript"

const source = readFileSync(new URL("../src/lib/postSubtitleLayout.ts", import.meta.url), "utf8")
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } })
const { subtitleLines, subtitleMargin } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`)

test("preview uses the same safe vertical travel as the rendered panel", () => {
  assert.equal(subtitleMargin(1350, 0, 748, 0), 1350 - 662)
  assert.equal(subtitleMargin(1350, 0, 748, 75), 1350 - 302)
  assert.equal(subtitleMargin(1920, 270, 1020, 100), 1920 - 270 - 182)
  assert.equal(subtitleMargin(1080, 0, 428, 100), 1080 - 182)
})

test("preview mirrors ASS line wrapping and keeps short lines intact", () => {
  assert.equal(subtitleLines("deputet, unë prapë nuk do të jem deputet"), "deputet, unë prapë\nnuk do të jem deputet")
  assert.equal(subtitleLines(">> Ja një sekondë."), "Ja një sekondë.")
  assert.equal(subtitleLines("Një fjali. Edhe një fjali pak më e gjatë."), "Një fjali.\nEdhe një fjali pak më e gjatë.")
})
