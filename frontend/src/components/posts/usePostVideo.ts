import { useEffect, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"

import { apiVideo, request } from "../../api/client"
import { artworkKey, postHeaders, postPath, type Design, type Post } from "../../api/posts"
import { excerptLength, videoRange } from "../../lib/videoTrim"
import type { Cue } from "./TrimSlider"

function useBlobUrl(blob?: Blob) {
  const [url, setUrl] = useState("")
  useEffect(() => {
    if (!blob) { setUrl(""); return }
    const next = URL.createObjectURL(blob)
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [blob])
  return url
}

export function usePostVideo(post: Post, design: Design, cue?: Cue) {
  const video = useRef<HTMLVideoElement>(null)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const { source } = post
  const range = videoRange(design.trim, excerptLength(source))
  const start = range.start_ms / 1000
  const end = range.end_ms / 1000
  const duration = end - start
  const pending = useRef<Cue | null>(null)

  // Local shorts are already seekable. Prepare a small proxy once for library excerpts.
  const excerpt = useQuery({
    queryKey: ["post-excerpt", post.id], enabled: open && !source.clip_id,
    queryFn: ({ signal }) => apiVideo(`/posts/${post.id}/excerpt`, { method: "POST", headers: postHeaders, signal }),
    staleTime: Infinity, gcTime: 0, retry: false,
  })
  const excerptUrl = useBlobUrl(excerpt.data)
  const src = source.clip_id ? `/api/v1/clips/${source.clip_id}/file` : excerptUrl

  // Time adjustments never change the artwork or trigger a render.
  const body = artworkKey(design)
  const custom = body !== artworkKey(post.design)
  const overlay = useQuery({
    queryKey: ["post-overlay", post.id, body], enabled: open && custom && !!design.headline.trim(),
    retry: false, gcTime: 0, staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const result = await request(`/posts/${post.id}/overlay.png`, { method: "POST", headers: postHeaders, body, signal })
      const panel: Post["video_panel"] = JSON.parse(result.headers.get("X-Video-Panel")!)
      return { panel, blob: await result.blob() }
    },
  })
  const overlayUrl = useBlobUrl(overlay.data?.blob)
  const layer = custom ? overlayUrl : `/api/v1/posts${postPath(post, "/overlay.png")}`
  const panel = overlay.data?.panel ?? post.video_panel

  function applyCue() {
    const player = video.current
    const next = pending.current
    if (!player || !next || !player.readyState) return
    pending.current = null
    player.pause()
    player.currentTime = next.ms / 1000
    setTime(Math.max(0, player.currentTime - start))
    if (next.play) void player.play().catch(() => setPlaying(false))
  }

  function show(next: Cue) {
    pending.current = next
    setOpen(true)
    setError(false)
    applyCue()
  }

  useEffect(() => {
    if (cue) show(cue)
  }, [cue])

  useEffect(() => {
    const player = video.current
    if (!player || !player.readyState || pending.current) return
    if (player.currentTime < start || player.currentTime >= end) {
      player.pause()
      player.currentTime = start
    }
    setTime(player.currentTime - start)
  }, [start, end])

  useEffect(() => {
    if (!playing || !open) return
    const player = video.current
    if (!player) return
    function stopAtEnd() {
      if (player && player.currentTime >= end) {
        player.pause()
        player.currentTime = Math.max(start, end - 0.04)
        setTime(duration)
      }
    }
    // timeupdate alone can be a quarter second late.
    const timer = window.setInterval(stopAtEnd, 16)
    player.addEventListener("timeupdate", stopAtEnd)
    return () => {
      window.clearInterval(timer)
      player.removeEventListener("timeupdate", stopAtEnd)
    }
  }, [playing, open, start, end, duration])

  function seek(seconds: number) {
    const target = start + Math.min(seconds, duration - 0.04)
    if (video.current?.readyState) video.current.currentTime = target
    else show({ ms: target * 1000, play: false })
    setTime(target - start)
  }

  function toggle() {
    const player = video.current
    if (!player) return
    if (!player.paused) { player.pause(); return }
    if (player.currentTime < start || player.currentTime >= end - 0.05) player.currentTime = start
    void player.play().catch(() => setPlaying(false))
  }

  return {
    video, open, playing, setPlaying, time, setTime, start, duration, panel, src, layer, seek, toggle, applyCue,
    error: error || !!excerpt.error || !!overlay.error,
    fail: () => setError(true),
    close: () => { setOpen(false); setPlaying(false); pending.current = null },
    play: () => show({ ms: range.start_ms, play: true }),
  }
}
