import { RotateCcw } from "lucide-react"
import { useRef } from "react"

import type { PostSubtitles } from "../../api/posts"

type Props = {
  options: PostSubtitles
  onChange: (options: PostSubtitles) => void
}

export function SubtitleAppearance({ options, onChange }: Props) {
  const { position = 0, background_opacity: opacity = 0 } = options
  const lastOpacity = useRef(45)

  return (
    <div className="space-y-3 rounded-lg border bg-white p-3 text-xs">
      <div>
        <div className="flex items-center justify-between gap-2">
          <label htmlFor="subtitle-position" className="font-semibold">Vertical position</label>
          <button type="button" disabled={!position && !opacity}
            onClick={() => onChange({ ...options, position: 0, background_opacity: 0 })}
            className="flex items-center gap-1 font-semibold text-slate-600 disabled:opacity-40">
            <RotateCcw className="size-3.5" /> Reset style
          </button>
        </div>
        <input id="subtitle-position" type="range" min="0" max="100" step="1" value={position}
          aria-valuetext={position + "% up from the bottom"}
          className="mt-1 block h-6 w-full cursor-pointer accent-coral"
          onChange={event => onChange({ ...options, position: event.target.valueAsNumber })} />
        <div className="flex justify-between text-slate-500">
          <span>Bottom</span><span className="tabular-nums">{position}%</span><span>Top</span>
        </div>
      </div>
      <div className="border-t pt-3">
        <label className="flex items-center gap-2 font-semibold">
          <input type="checkbox" className="size-4 accent-coral" checked={opacity > 0}
            onChange={event => {
              if (opacity) lastOpacity.current = opacity
              onChange({ ...options, background_opacity: event.target.checked ? lastOpacity.current : 0 })
            }} />
          Subtitle background
        </label>
        {opacity > 0 && <label className="mt-2 flex items-center gap-3 text-slate-600">
          Opacity
          <input type="range" aria-label="Background opacity" min="1" max="100" value={opacity}
            aria-valuetext={opacity + "%"} className="h-6 min-w-0 flex-1 cursor-pointer accent-coral"
            onChange={event => onChange({ ...options, background_opacity: event.target.valueAsNumber })} />
          <span className="w-9 text-right tabular-nums">{opacity}%</span>
        </label>}
      </div>
    </div>
  )
}
