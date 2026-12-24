import type { TranscriptSegment } from "../types"

export type SubtitleEdits = Record<string, string>

export function selectedSubtitleEdits(selected: TranscriptSegment[], edits: SubtitleEdits) {
  return selected
    .filter((segment) => edits[segment.id] != null && edits[segment.id].trim() !== segment.text)
    .map((segment) => ({ segment_id: segment.id, text: edits[segment.id].trim() }))
}

export function subtitleEditError(selected: TranscriptSegment[], edits: SubtitleEdits) {
  if (selected.some((segment) => edits[segment.id] != null && !edits[segment.id].trim())) return "Subtitle text cannot be empty. Enter the corrected words or restore the original."
  if (selected.some((segment) => (edits[segment.id]?.length ?? 0) > 4000)) return "Each subtitle line must be 4,000 characters or fewer."
  return null
}

export type GrammarLine = { id: string; text: string; clip_edited?: boolean }
export type Correction = { index: number; text: string }

// Use untouched lines as context. A saved edit, a restored line, or an earlier
// check of the same source wording always takes priority over an automatic pass.
export function uncheckedLines(lines: GrammarLine[], edits: SubtitleEdits, checked: SubtitleEdits) {
  return new Set(lines.filter(line =>
    !line.clip_edited && edits[line.id] == null && checked[line.id] !== line.text
  ).map(line => line.id))
}

export function grammarEdits(lines: GrammarLine[], pending: Set<string>, changes: Correction[], limit: number) {
  const edits: SubtitleEdits = {}
  for (const { index, text } of changes) {
    const line = lines[index]
    if (line && pending.has(line.id) && text.trim() && text.length <= limit && text !== line.text) {
      edits[line.id] = text
    }
  }
  return edits
}
