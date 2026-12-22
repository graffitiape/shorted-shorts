import { Pause, Play, Volume2, VolumeX, X } from "lucide-react"
import { useRef, useState } from "react"

import { postImage, postPath, type Post } from "../../api/posts"
import { formatDuration } from "../../lib/utils"

// Stream the local short through the same transparent artwork used by the MP4 renderer.
export function ShortPreview({ post, compact = false }: { post: Post; compact?: boolean }) {
  const video = useRef<HTMLVideoElement>(null)
  const [open, setOpen] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [ready, setReady] = useState(false)
  const [muted, setMuted] = useState(false)
  const [time, setTime] = useState(0)
  const [error, setError] = useState(false)
  const { source, design, video_panel: panel } = post
  if (!source.clip_id || !panel) return null

  const duration = ((source.end_ms ?? 0) - (source.start_ms ?? 0)) / 1000
  const panelHeight = panel.bottom - panel.top
  // Match the crop of the centered landscape area in a fit/blur short.
  const width = source.trim_padding ? Math.max(1080, panelHeight * 16 / 9) : 1080
  const height = source.trim_padding ? width * 9 / 16 : panelHeight
  const focus = design.focus / 100
  const position = source.trim_padding ? "center" : `${design.focus}% ${design.focus}%`

  function onPlay() {
    // Avoid overlapping audio when previewing different cards in the library.
    document.querySelectorAll<HTMLVideoElement>("video[data-short-preview]").forEach(other => {
      if (other !== video.current && !other.paused) other.pause()
    })
    setPlaying(true)
  }

  function toggle() {
    const player = video.current
    if (!player) return
    if (player.paused) void player.play().catch(() => setPlaying(false))
    else player.pause()
  }

  return (
    <div className="mx-auto w-full" style={compact ? undefined : { maxWidth: `${62 * 1080 / panel.height}vh` }}>
      <div className="relative overflow-hidden bg-black" style={{ aspectRatio: `1080 / ${panel.height}` }}>
        {open && !error ? <>
          <video ref={video} data-short-preview="" autoPlay playsInline muted={muted}
            className="absolute object-cover" aria-label={design.headline}
            style={{ width: `${100 * width / 1080}%`, maxWidth: "none", height: `${100 * height / panel.height}%`,
              left: `${100 * (1080 - width) * focus / 1080}%`, objectPosition: position,
              top: `${100 * (panel.top + (panelHeight - height) * focus) / panel.height}%` }}
            src={`/api/v1/clips/${source.clip_id}/file`}
            onPlay={onPlay} onPause={() => setPlaying(false)}
            onTimeUpdate={event => setTime(event.currentTarget.currentTime)}
            onError={() => setError(true)} />
          <img className="pointer-events-none absolute inset-0 h-full w-full" alt=""
            src={`/api/v1/posts${postPath(post, "/overlay.png")}`} onLoad={() => setReady(true)} onError={() => setError(true)} />
          {!ready && <img className="absolute inset-0 h-full w-full" alt="" src={postImage(post, true)} />}
          <button type="button" className="absolute inset-0 z-20" onClick={toggle}
            aria-label={playing ? "Pause video" : "Resume video"} />
        </> : <>
          <img loading="lazy" src={postImage(post, true)} alt={design.headline} className="h-full w-full" />
          {!error && <button type="button" aria-label={`Play short · ${design.headline}`}
            className="absolute left-3 top-3 z-20 flex items-center gap-2 rounded-full bg-black/75 px-3 py-2 text-xs font-semibold tabular-nums text-white shadow hover:bg-black"
            onClick={() => { setTime(0); setReady(false); setPlaying(false); setOpen(true) }}>
            <Play className="size-4 fill-current" /> {formatDuration(duration)}
          </button>}
        </>}
      </div>
      {error && <p className="bg-ink p-3 text-xs text-white">Video unavailable. The saved cover is still editable.</p>}
      {open && !error && <div className="relative z-20 flex items-center gap-2 bg-ink px-2 py-1 text-white">
        <button type="button" className="p-2" aria-label={playing ? "Pause" : "Play"} onClick={toggle}>
          {playing ? <Pause className="size-4" /> : <Play className="size-4" />}
        </button>
        <input type="range" className="min-w-0 flex-1 accent-coral" aria-label="Video position" step="0.1"
          min={0} max={duration} value={time} onChange={event => {
            if (video.current) video.current.currentTime = Number(event.target.value)
          }} />
        <span className="text-xs tabular-nums">{formatDuration(time)}</span>
        <button type="button" className="p-2" aria-label={muted ? "Unmute" : "Mute"} onClick={() => setMuted(!muted)}>
          {muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
        </button>
        <button type="button" className="p-2" aria-label="Show cover" onClick={() => setOpen(false)}>
          <X className="size-4" />
        </button>
      </div>}
    </div>
  )
}
