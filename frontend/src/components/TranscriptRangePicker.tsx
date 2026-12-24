import { Search } from "lucide-react"
import { useEffect, useId, useMemo, useRef, useState } from "react"

import type { SubtitleEdits } from "../lib/clipSubtitleEdits"
import { segmentsInRange, toggleTranscriptSegment, type ClipRange } from "../lib/transcriptSelection"
import { cn } from "../lib/utils"
import type { TranscriptSegment } from "../types"
import { TranscriptSelectionRow } from "./TranscriptSelectionRow"
import { Button } from "./ui/Button"

type Props = {
  segments: TranscriptSegment[]
  range: ClipRange
  onChange: (range: ClipRange) => void
  compact?: boolean
  checking?: boolean
  disabled?: boolean
  textEdits?: SubtitleEdits
  onTextChange?: (id: string, text: string) => void
}

export function TranscriptRangePicker({ segments, range, onChange, compact = false, checking = false, disabled = false, textEdits, onTextChange }: Props) {
  const [search, setSearch] = useState("")
  const descriptionId = useId()
  const listRef = useRef<HTMLDivElement>(null)
  const positionedOnOpen = useRef(false)
  const selected = useMemo(() => segmentsInRange(segments, range), [segments, range.startMs, range.endMs])
  const firstSelectedId = selected[0]?.id
  const selectedIds = new Set(selected.map((segment) => segment.id))
  const filtered = useMemo(() => segments.filter(segment => (textEdits?.[segment.id] ?? segment.text).toLowerCase().includes(search.trim().toLowerCase())), [segments, search, textEdits])
  const hiddenCount = selected.length - filtered.filter((segment) => selectedIds.has(segment.id)).length

  useEffect(() => {
    if (!compact || !firstSelectedId || positionedOnOpen.current) return

    // The list has no measurable rows until the parent opens its native dialog.
    const frame = requestAnimationFrame(() => {
      const list = listRef.current
      const firstSelected = list?.querySelector<HTMLElement>('[data-selected="true"]')
      if (!list?.clientHeight || !firstSelected) return

      const rowTop = firstSelected.getBoundingClientRect().top
      const listTop = list.getBoundingClientRect().top
      list.scrollTop += rowTop - listTop
      positionedOnOpen.current = true
    })

    return () => cancelAnimationFrame(frame)
  }, [compact, firstSelectedId])

  return (
    <div>
      <div className="space-y-3 border-b p-4">
        <p id={descriptionId} className="text-xs leading-5 text-slate-500">Check the first and last lines you want. Everything between them is included. Uncheck an edge to trim, or use a line’s Start / End buttons.</p>
        <div className="relative"><Search className="absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><input aria-label="Search subtitles" value={search} onChange={(event) => setSearch(event.target.value)} className="field pl-10" placeholder="Find words in the subtitles…" /></div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p aria-live="polite" className="text-xs font-medium text-slate-500">{selected.length} {selected.length === 1 ? "line" : "lines"} included{hiddenCount > 0 && ` · ${hiddenCount} hidden by search`}</p>
          <Button type="button" variant="ghost" size="sm" disabled={disabled || (range.startMs == null && range.endMs == null)} onClick={() => onChange({ startMs: null, endMs: null })}>Clear selection</Button>
        </div>
      </div>
      <div ref={listRef} className={cn("relative divide-y overflow-y-auto", compact ? "max-h-80" : "max-h-[720px]")}>
        {filtered.map((segment) => (
          <TranscriptSelectionRow
            key={segment.id}
            segment={segment}
            selected={selectedIds.has(segment.id)}
            interior={selectedIds.has(segment.id) && segment.id !== selected[0]?.id && segment.id !== selected.at(-1)?.id}
            disabled={disabled}
            descriptionId={descriptionId}
            checking={checking && textEdits?.[segment.id] == null}
            editedText={textEdits?.[segment.id]}
            onTextChange={onTextChange ? (text) => onTextChange(segment.id, text) : undefined}
            onToggle={() => onChange(toggleTranscriptSegment(segments, range, segment.id))}
            onStart={() => onChange({ startMs: segment.start_ms, endMs: range.endMs != null && range.endMs > segment.start_ms ? range.endMs : segment.end_ms })}
            onEnd={() => onChange({ startMs: range.startMs != null && range.startMs < segment.end_ms ? range.startMs : segment.start_ms, endMs: segment.end_ms })}
          />
        ))}
        {!filtered.length && <p className="px-5 py-10 text-center text-sm text-slate-500">{segments.length ? `No subtitle lines match “${search}”.` : "Subtitles are not available yet."}</p>}
      </div>
    </div>
  )
}
