import { Flag, RotateCcw } from "lucide-react"
import { useId } from "react"

import { cn, formatTimestamp } from "../lib/utils"
import type { TranscriptSegment } from "../types"

type Props = {
  segment: TranscriptSegment
  selected: boolean
  interior: boolean
  disabled: boolean
  descriptionId: string
  onToggle: () => void
  onStart: () => void
  onEnd: () => void
  checking: boolean
  editedText?: string
  onTextChange?: (text: string) => void
}

export function TranscriptSelectionRow({ segment, selected, interior, disabled, descriptionId, checking, onToggle, onStart, onEnd, editedText, onTextChange }: Props) {
  const checkboxId = useId()
  const waiting = selected && checking
  const corrected = editedText != null && editedText !== segment.text
  return (
    <div data-selected={selected} className={cn("flex items-start gap-3 px-4 py-3 transition-colors", selected ? "bg-coral/5" : "hover:bg-slate-50")}>
      <input
        id={checkboxId}
        type="checkbox"
        checked={selected}
        disabled={disabled || interior}
        onChange={onToggle}
        aria-describedby={descriptionId}
        aria-label={`Include subtitle at ${formatTimestamp(segment.start_ms)}: ${waiting ? "Checking grammar" : editedText ?? segment.text}`}
        title={interior ? "Use Start here or End here to trim to this line." : undefined}
        className="mt-1 size-4 shrink-0 accent-coral focus-visible:outline-coral disabled:cursor-default"
      />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold tabular-nums text-slate-400"><span>{formatTimestamp(segment.start_ms)} → {formatTimestamp(segment.end_ms)}</span>{corrected && <span className="text-coral">Edited</span>}</div>
        {selected && onTextChange ? (
          <>
            <textarea aria-label={`Subtitle text at ${formatTimestamp(segment.start_ms)}`} className="field mt-2 min-h-20 resize-y leading-6" rows={2} maxLength={4000} placeholder={waiting ? "Checking grammar…" : undefined} disabled={disabled || waiting} value={waiting ? "" : editedText ?? segment.text} onChange={(event) => onTextChange(event.target.value)} />
            {corrected && <button type="button" disabled={disabled} onClick={() => onTextChange(segment.text)} className="mt-1 inline-flex items-center gap-1 text-xs text-slate-500 hover:text-ink"><RotateCcw className="size-3" /> Restore original</button>}
          </>
        ) : <label htmlFor={checkboxId} className={cn("mt-1 block cursor-pointer text-sm leading-6", selected ? "text-ink" : "text-slate-600")}>{editedText ?? segment.text}</label>}
      </div>
      <div className="flex shrink-0 flex-col gap-1">
        <button type="button" onClick={onStart} disabled={disabled} className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-slate-500 hover:bg-slate-100 hover:text-ink focus-visible:outline-coral disabled:opacity-50" aria-label={`Start clip at ${formatTimestamp(segment.start_ms)}`} title="Start here"><Flag className="size-3" /><span className="hidden sm:inline">Start</span></button>
        <button type="button" onClick={onEnd} disabled={disabled} className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-slate-500 hover:bg-slate-100 hover:text-ink focus-visible:outline-coral disabled:opacity-50" aria-label={`End clip at ${formatTimestamp(segment.end_ms)}`} title="End here"><Flag className="size-3 rotate-180" /><span className="hidden sm:inline">End</span></button>
      </div>
    </div>
  )
}
