import { Play, RotateCcw, Scissors } from "lucide-react"

import type { VideoTrim } from "../../api/posts"
import { moveHandle, trimTime, videoRange } from "../../lib/videoTrim"

export type Cue = { ms: number; play: boolean }

type Props = {
  duration: number
  trim: VideoTrim | null
  disabled: boolean
  onChange: (trim: VideoTrim | null) => void
  onCue: (cue: Cue) => void
}

export function TrimSlider({ duration, trim, disabled, onChange, onCue }: Props) {
  const { start_ms: start, end_ms: end } = videoRange(trim, duration)
  const ticks = Math.ceil(duration / 100)
  function change(edge: "start" | "end", tick: number) {
    const next = moveHandle(trim, duration, edge, tick)
    const range = videoRange(next, duration)
    onChange(next)
    onCue({ ms: edge === "start" ? range.start_ms : range.end_ms - 40, play: false })
  }

  return (
    <fieldset disabled={disabled} aria-label="Trim video" className="min-w-0 rounded-xl border bg-slate-50 p-3 text-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-2 font-semibold"><Scissors className="size-4 text-coral" /> Trim video</span>
        <button type="button" className="flex items-center gap-1 text-xs font-semibold text-slate-600 disabled:opacity-40"
          disabled={!trim} onClick={() => { onChange(null); onCue({ ms: 0, play: false }) }}>
          <RotateCcw className="size-3.5" /> Reset trim
        </button>
      </div>
      <div className="mt-3 flex justify-between text-xs font-medium tabular-nums text-slate-600">
        <span>Start {trimTime(start)}</span><span>End {trimTime(end)}</span>
      </div>
      <div className="relative my-1 flex h-10 items-center">
        <div className="relative mx-5 h-3 w-full rounded-full bg-slate-200">
          <div className="absolute inset-y-0 bg-coral/80" style={{ left: start / duration * 100 + "%", right: (1 - end / duration) * 100 + "%" }} />
        </div>
        <input type="range" aria-label="Trim start" aria-valuetext={trimTime(start)}
          className="trim-handle left-0" min={0} max={ticks} step={1} value={start / 100}
          onChange={e => change("start", e.target.valueAsNumber)} />
        <input type="range" aria-label="Trim end" aria-valuetext={trimTime(end)}
          className="trim-handle right-0" min={0} max={ticks} step={1} value={Math.ceil(end / 100)}
          onChange={e => change("end", e.target.valueAsNumber)} />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs tabular-nums text-slate-600">Duration <strong className="text-ink">{trimTime(end - start)}</strong> / {trimTime(duration)}</span>
        <button type="button" className="flex items-center gap-1.5 rounded-lg bg-ink px-3 py-2 text-xs font-semibold text-white"
          onClick={() => onCue({ ms: start, play: true })}>
          <Play className="size-3.5" /> Preview cut
        </button>
      </div>
    </fieldset>
  )
}
