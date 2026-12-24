import { Pause, Play, Volume2, VolumeX, X } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { postImage, type Post, type Design } from "../../api/posts"
import { trimTime } from "../../lib/videoTrim"
import { PlayingSubtitle } from "./PlayingSubtitle"
import { usePostSubtitles } from "./usePostSubtitles"
import { usePostVideo } from "./usePostVideo"
import type { Cue } from "./TrimSlider"

// Stream the local short through the same transparent artwork used by the MP4 renderer.
type Props = { post: Post; compact?: boolean; checking?: boolean; design?: Design; cue?: Cue; poster?: string }

export function ShortPreview({ post, compact = false, checking = false, design = post.design, cue, poster }: Props) {
  const [muted, setMuted] = useState(false)
  const [ready, setReady] = useState("")
  const { source } = post
  const { video, open, playing, setPlaying, time, setTime, start, duration, panel, src, layer, seek,
    toggle, applyCue, error, fail, close, play } = usePostVideo(post, design, cue)
  const showSubtitles = open && !checking && design.subtitles?.enabled !== false
  const cues = usePostSubtitles(post.id, showSubtitles || (!compact && design.subtitles?.enabled !== false))
  const style = [design.subtitles?.position ?? 0, design.subtitles?.background_opacity ?? 0].join("/")
  const previousStyle = useRef(style)
  // Start on a spoken frame when adjusting the cover. Never move a playing
  // or paused video away from the point the editor chose.
  useEffect(() => {
    if (style === previousStyle.current) return
    previousStyle.current = style
    if (compact || open || !design.subtitles?.enabled) return
    const first = cues.data?.find(line => line.end_ms > start * 1000 && line.start_ms < (start + duration) * 1000)
    if (first) {
      const left = Math.max(first.start_ms, start * 1000)
      const right = Math.min(first.end_ms, (start + duration) * 1000)
      seek((left + right) / 2000 - start)
    }
  }, [style, compact, open, design.subtitles?.enabled, cues.data, start, duration, seek])
  if (!panel) return null
  const still = poster || postImage(post, true)
  const canvasHeight = { portrait: 1350, square: 1080, reel: 1920 }[design.format]
  const scale = 1080 / canvasHeight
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

  return (
    <div className="mx-auto w-full" style={compact ? undefined : { maxWidth: `calc(clamp(270px, 100dvh - 410px, 56vh) * ${scale})` }}>
      <div className="relative overflow-hidden bg-black" style={{ aspectRatio: `1080 / ${canvasHeight}` }}>
        {open && !error && src ? <>
          <video ref={video} data-short-preview="" playsInline onLoadedMetadata={applyCue} muted={muted}
            className="absolute object-cover" aria-label={design.headline}
            style={{ width: `${100 * width / 1080}%`, maxWidth: "none", height: `${100 * height / panel.height}%`,
              left: `${100 * (1080 - width) * focus / 1080}%`, objectPosition: position,
              top: `${100 * (panel.top + (panelHeight - height) * focus) / panel.height}%` }}
            src={src}
            onPlay={onPlay} onPause={() => setPlaying(false)}
            onTimeUpdate={event => setTime(Math.max(0, Math.min(duration, event.currentTarget.currentTime - start)))}
            onError={fail} />
          {layer && <img className="pointer-events-none absolute inset-0 h-full w-full" alt=""
            src={layer} onLoad={() => setReady(layer)} onError={fail} />}
          {showSubtitles && cues.data && <PlayingSubtitle video={video} cues={cues.data}
            options={design.subtitles} {...panel} />}
          {(!layer || ready !== layer) && <img className="absolute inset-0 h-full w-full" alt="" src={still} />}
          <button type="button" className="absolute inset-0 z-20" onClick={toggle}
            aria-label={playing ? "Pause video" : "Resume video"} />
        </> : <>
          <img loading="lazy" src={still} alt={design.headline} className="h-full w-full" />
          {open && !error && !src && <p role="status" className="absolute inset-0 grid place-items-center bg-black/60 text-sm font-semibold text-white">Preparing video…</p>}
          {!open && !error && <button type="button" aria-label={`Play short · ${design.headline}`}
            className="absolute left-3 top-3 z-20 flex items-center gap-2 rounded-full bg-black/75 px-3 py-2 text-xs font-semibold tabular-nums text-white shadow hover:bg-black"
            onClick={play}>
            <Play className="size-4 fill-current" /> {trimTime(duration * 1000)}
          </button>}
        </>}
      </div>
      {showSubtitles && cues.error && <p className="text-xs text-red-700">Subtitles unavailable.</p>}
      {error && <p className="bg-ink p-3 text-xs text-white">Video unavailable. The saved cover is still editable.</p>}
      {!error && (!compact || (open && src)) && <div className="relative z-20 flex items-center gap-2 bg-ink px-2 py-1 text-white">
        <button type="button" className="p-2" aria-label={playing ? "Pause" : "Play"} onClick={open && src ? toggle : play}>
          {playing ? <Pause className="size-4" /> : <Play className="size-4" />}
        </button>
        <input type="range" className="min-w-0 flex-1 accent-coral" aria-label="Video position" step="0.1"
          min={0} max={duration} value={open ? time : 0} onChange={event => seek(event.target.valueAsNumber)} />
        <span className="text-xs tabular-nums">{trimTime(open ? time * 1000 : 0)}</span>
        <button type="button" className="p-2" aria-label={muted ? "Unmute" : "Mute"} onClick={() => setMuted(!muted)}>
          {muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
        </button>
        <button type="button" className="p-2 disabled:opacity-30" aria-label="Show cover" disabled={!open} onClick={close}>
          <X className="size-4" />
        </button>
      </div>}
    </div>
  )
}
