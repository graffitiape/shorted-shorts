import { useMutation } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight, Download, Play } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { apiVideo, request } from "../../api/client"
import { artworkKey, postHeaders, postImage, type Design, type Post } from "../../api/posts"
import { InlineNotice } from "../InlineNotice"
import { Button } from "../ui/Button"
import { ShortPreview } from "./ShortPreview"
import { TrimSlider, type Cue } from "./TrimSlider"
import { excerptLength } from "../../lib/videoTrim"
import { Card } from "../ui/Card"

type Props = {
  post: Post
  design: Design
  dirty: boolean
  complete: boolean
  disabled: boolean
  checking: boolean
  onSave: () => void
  onTrim: (trim: Design["trim"]) => void
  selectPage: (index: number) => void
}

export function PostPreview({ post, design, dirty, complete, disabled, checking, selectPage, onTrim, onSave }: Props) {
  const touch = useRef<{ x: number; y: number } | null>(null)
  const index = design.page_number - 1
  const [cue, setCue] = useState<Cue>()
  const [preview, setPreview] = useState("")
  const [error, setError] = useState("")
  const empty = index > 0 && !design.body.trim()
  const moving = index === 0 && ["clip", "video"].includes(post.source.kind)
  const body = JSON.stringify({ ...design, caption: "" })
  const stillBody = artworkKey(design)
  const needsPreview = dirty && stillBody !== artworkKey(post.design)
  const movie = useMutation({
    mutationFn: async (layout: string) => {
      const blob = await apiVideo(`/posts/${post.id}/movie`, { method: "POST", headers: postHeaders, body: layout })
      return { blob, layout }
    },
  })
  const [playback, setPlayback] = useState("")
  useEffect(() => {
    const url = movie.data ? URL.createObjectURL(movie.data.blob) : ""
    setPlayback(url)
    return () => URL.revokeObjectURL(url)
  }, [movie.data])
  const active = playback && movie.data?.layout === body

  useEffect(() => {
    if (!needsPreview) {
      setPreview("")
      setError("")
      return
    }
    const controller = new AbortController()
    let url = ""
    const timer = window.setTimeout(async () => {
      try {
        const result = await request(`/posts/${post.id}/preview`, {
          method: "POST", headers: postHeaders, body: stillBody, signal: controller.signal,
        })
        const blob = await result.blob()
        if (controller.signal.aborted) return
        url = URL.createObjectURL(blob)
        setPreview(url)
        setError("")
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Preview failed.")
      }
    }, 250)
    return () => {
      clearTimeout(timer)
      controller.abort()
      URL.revokeObjectURL(url)
    }
  }, [stillBody, needsPreview, post.id, post.revision])

  return (
    <Card className="min-w-0 space-y-4 p-4 lg:sticky lg:top-5">
      <div className="flex items-center justify-between">
        <span className="eyebrow">{active ? "Video preview" : "Live preview"} · {design.page_number} / {design.page_count}</span>
        <span className="text-xs text-slate-500">1080 × {{ square: 1080, portrait: 1350, reel: 1920 }[design.format]}</span>
      </div>
      <div className="grid min-h-40 place-items-center overflow-hidden rounded-xl bg-slate-100"
        onTouchStart={event => {
          const point = event.touches[0]
          touch.current = event.touches.length === 1 ? { x: point.clientX, y: point.clientY } : null
        }}
        onTouchEnd={event => {
          if ((event.target as HTMLElement).closest("input, button") || disabled || active || !touch.current || design.page_count === 1) return
          const point = event.changedTouches[0]
          const dx = point.clientX - touch.current.x
          const dy = point.clientY - touch.current.y
          touch.current = null
          const next = index + (dx < 0 ? 1 : -1)
          if (Math.abs(dx) > Math.max(50, Math.abs(dy) * 1.5) && next >= 0 && next < design.page_count) selectPage(next)
        }}>
        {empty ? <p className="text-sm text-slate-500">Enter page text to preview</p> : active ? <video className="max-h-[62vh] w-full" controls src={playback} /> :
          moving && post.video_panel ? <ShortPreview post={post} design={design} checking={checking} cue={cue} poster={needsPreview ? preview : undefined} /> :
          needsPreview && !preview ? <p className="text-sm text-slate-500">{error ? "Check page text" : "Updating preview…"}</p> :
          <img className="max-h-[62vh] max-w-full object-contain" src={needsPreview ? preview : postImage(post, true, index)}
            alt={index === 0 ? design.headline : design.body} />}
      </div>
      {moving && <TrimSlider duration={excerptLength(post.source)} trim={design.trim} disabled={disabled}
        onChange={onTrim} onCue={next => { movie.reset(); setCue(next) }} />}
      {design.page_count > 1 && <div className="flex items-center justify-between gap-2">
        <Button variant="secondary" size="sm" aria-label="Previous page" disabled={disabled || index === 0}
          onClick={() => selectPage(index - 1)}><ChevronLeft className="size-4" /></Button>
        <div className="flex flex-wrap justify-center gap-1.5" aria-hidden="true">
          {Array.from({ length: design.page_count }, (_, i) =>
            <span key={i} className={i === index ? "size-2 rounded-full bg-coral" : "size-2 rounded-full bg-slate-200"} />)}
        </div>
        <Button variant="secondary" size="sm" aria-label="Next page" disabled={disabled || index === design.page_count - 1}
          onClick={() => selectPage(index + 1)}><ChevronRight className="size-4" /></Button>
      </div>}
      {error && <InlineNotice tone="error" message={error} />}
      <div className="flex flex-wrap gap-2">
        {moving && dirty && <Button disabled={disabled || checking || !complete} onClick={onSave}>
          {disabled ? "Saving…" : "Save post"}
        </Button>}
        {active ? <>
          <a download="demokracia-sot.mp4" href={playback}
            className="inline-flex items-center gap-2 rounded-xl bg-coral px-4 py-2 text-sm font-semibold text-white">
            <Download className="size-4" /> Download MP4
          </a>
          <Button variant="secondary" onClick={() => movie.reset()}>Show cover</Button>
        </> : <>
          {!dirty && !empty ? <a href={postImage(post, false, index)} download={`demokracia-sot-${design.page_number}.jpg`}
            className="inline-flex items-center gap-2 rounded-xl border bg-white px-4 py-2 text-sm font-semibold">
            <Download className="size-4" /> Download JPG
          </a> : !moving && <p className="self-center text-xs text-slate-500">Save changes to download images.</p>}
          {!dirty && complete && design.page_count > 1 && <a href={`/api/v1/posts/${post.id}/carousel.zip?revision=${post.revision}`} download
            className="inline-flex items-center gap-2 rounded-xl bg-coral px-4 py-2 text-sm font-semibold text-white">
            <Download className="size-4" /> Download all {design.page_count} pages · ZIP
          </a>}
          {moving && <Button variant="secondary" disabled={disabled || checking || movie.isPending || !design.headline.trim()} onClick={() => { setCue(undefined); movie.mutate(body) }}>
            <Play className="size-4" /> {movie.isPending ? "Rendering…" : "Render MP4"}
          </Button>}
        </>}
      </div>
      {moving && <p className="text-xs leading-5 text-slate-500">Render MP4 uses the selected range with audio, branding and your subtitle settings. Trimming keeps your original video and cover intact.</p>}
      {movie.error && <InlineNotice tone="error" message={movie.error.message} />}
    </Card>
  )
}
