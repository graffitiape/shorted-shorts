import { useState } from "react"
import { Captions, RotateCcw } from "lucide-react"

import type { PostSubtitles } from "../../api/posts"
import { trimTime } from "../../lib/videoTrim"
import { SubtitleProofread } from "../SubtitleProofread"
import { Button } from "../ui/Button"
import { SubtitleAppearance } from "./SubtitleAppearance"
import type { usePostSubtitleDraft } from "./usePostSubtitles"

type Props = {
  draft: ReturnType<typeof usePostSubtitleDraft>
  onChange: (options: PostSubtitles) => void
}

export function PostSubtitleEditor({ draft, onChange }: Props) {
  const [expanded, setExpanded] = useState(false)
  const { options, range, lines, change, cues, grammar } = draft
  const { enabled, edits } = options
  return (
    <div className="space-y-3 rounded-xl border bg-slate-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="flex items-center gap-2 font-semibold">
          <input type="checkbox" className="size-4 accent-coral" checked={enabled}
            onChange={event => onChange({ ...options, enabled: event.target.checked })} />
          Show subtitles
        </label>
        {enabled && !!lines.length && <Button type="button" variant="secondary" size="sm"
          aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
          <Captions className="size-4" /> {expanded ? "Hide editor" : "Edit subtitles"} · {lines.length}
        </Button>}
      </div>
      {enabled && (cues.error ? <p className="text-xs text-red-700">Could not load subtitles.</p>
        : cues.isPending ? <p className="text-xs">Loading subtitles…</p>
        : !lines.length ? <p className="text-xs text-slate-600">No transcript in this cut.</p>
        : <>
          <SubtitleAppearance options={options} onChange={onChange} />
          <SubtitleProofread automatic={grammar} lines={lines.map(({ id, text }) => ({ id, text: edits[id] ?? text }))}
            onApply={change} limit={80} />
          {Object.values(edits).some(text => !text.trim()) && (
            <p role="alert" className="text-xs text-red-700">Fill or restore any blank subtitle before saving.</p>
          )}
          {expanded && !grammar.busy && <div className="max-h-80 space-y-2 overflow-y-auto border-t pt-2">
            {lines.map(line => {
              const time = trimTime(Math.max(0, line.start_ms - range.start_ms))
              return <div key={line.id} className="flex items-center gap-2">
                <span className="text-xs tabular-nums text-slate-500">{time}</span>
                <textarea className="field min-w-0 flex-1 resize-y p-2" rows={2} maxLength={80}
                  aria-label={`Subtitle at ${time}`} value={edits[line.id] ?? line.text}
                  onChange={event => change({ [line.id]: event.target.value })} />
                <button type="button" className="p-1 disabled:opacity-25" aria-label={`Restore subtitle at ${time}`}
                  disabled={edits[line.id] === undefined} onClick={() => change({ [line.id]: line.text })}>
                  <RotateCcw className="size-4" />
                </button>
              </div>
            })}
          </div>}
          <p className="text-xs leading-5 text-slate-600">Subtitles appear during playback and in the MP4. Edits apply to this post only.</p>
        </>)}
    </div>
  )
}
