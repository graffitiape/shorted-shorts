import { useEffect, useState, type RefObject } from "react"

import type { PostSubtitles, SubtitleCue } from "../../api/posts"
import { subtitleLines, subtitleMargin } from "../../lib/postSubtitleLayout"

type Props = {
  video: RefObject<HTMLVideoElement | null>
  cues: SubtitleCue[]
  options?: PostSubtitles
  top: number
  bottom: number
  height: number
}

export function PlayingSubtitle({ video, cues, options, top, bottom, height }: Props) {
  const [line, setLine] = useState<SubtitleCue>()
  useEffect(() => {
    const player = video.current
    if (!player) return
    let frame = 0
    function sync() {
      if (!player) return
      cancelAnimationFrame(frame)
      const ms = player.currentTime * 1000
      setLine(cues.find(cue => cue.start_ms <= ms && ms < cue.end_ms))
      if (!player.paused && !player.ended) frame = requestAnimationFrame(sync)
    }
    const events = ["play", "pause", "seeked", "loadedmetadata"]
    events.forEach(name => player.addEventListener(name, sync))
    sync()
    return () => {
      events.forEach(name => player.removeEventListener(name, sync))
      cancelAnimationFrame(frame)
    }
  }, [video, cues])

  if (!line) return null
  const margin = subtitleMargin(height, top, bottom, options?.position ?? 0)
  const opacity = options?.background_opacity ?? 0
  return (
    <div className="pointer-events-none absolute inset-x-0 flex items-end justify-center"
      style={{ top: top / height * 100 + "%", bottom: margin / height * 100 + "%", containerType: "inline-size" }}>
      <span data-playing-subtitle="" className="box-content max-w-[85%] whitespace-pre-line break-words text-center font-bold text-white"
        style={{ fontFamily: "Arial, sans-serif", fontSize: "4.25cqw", lineHeight: 1.13,
          WebkitTextStroke: opacity ? "0.37cqw #181b25" : "0.7cqw #181b25", paintOrder: "stroke fill",
          textShadow: opacity ? undefined : "0 0.2cqw 0.5cqw black",
          backgroundColor: "rgba(0,0,0," + opacity / 100 + ")",
          padding: "1.1cqw", marginBottom: "-1.1cqw" }}>
        {subtitleLines(options?.edits[line.id] ?? line.text)}
      </span>
    </div>
  )
}
