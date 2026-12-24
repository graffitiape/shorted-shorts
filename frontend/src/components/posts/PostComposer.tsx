import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Clapperboard, Film, Link2, Loader2, Sparkles } from "lucide-react"
import { useState } from "react"
import { useNavigate } from "react-router-dom"

import { api } from "../../api/client"
import { postAction } from "../../api/posts"
import { cn, formatTimestamp } from "../../lib/utils"
import type { Candidate, Clip, Video } from "../../types"
import { EditorialStyleSelect } from "../EditorialStyleSelect"
import { defaultEditorialStyle, type EditorialStyle } from "../../lib/editorialStyle"
import { InlineNotice } from "../InlineNotice"
import { Button } from "../ui/Button"
import { Card } from "../ui/Card"

const modes = [
  { id: "text", label: "Prompt or article", icon: Link2 },
  { id: "video", label: "Video", icon: Film },
  { id: "clip", label: "Clip", icon: Clapperboard },
] as const

type Mode = typeof modes[number]["id"]

export function PostComposer({ video, clip }: { video: string | null; clip: string | null }) {
  const navigate = useNavigate()
  const [style, setStyle] = useState<EditorialStyle>(defaultEditorialStyle)
  const cache = useQueryClient()
  const [mode, setMode] = useState<Mode>(clip ? "clip" : video ? "video" : "text")
  const [videoId, setVideoId] = useState(video ?? "")
  const [clipId, setClipId] = useState(clip ?? "")
  const [count, setCount] = useState(1)
  const [prompt, setPrompt] = useState("")
  const [range, setRange] = useState({ start: "0", end: "30" })
  const [choice, setChoice] = useState("")
  const videos = useQuery({ queryKey: ["videos"], queryFn: () => api<Video[]>("/videos"), enabled: mode === "video" })
  const clips = useQuery({ queryKey: ["clips"], queryFn: () => api<Clip[]>("/clips"), enabled: mode === "clip" })
  const candidates = useQuery({
    queryKey: ["candidates", videoId], queryFn: () => api<Candidate[]>(`/videos/${videoId}/candidates`),
    enabled: mode === "video" && !!videoId,
  })
  const selected = videos.data?.find(item => item.id === videoId)
  const picked = candidates.data?.find(item => item.id === (choice || candidates.data[0]?.id))
  const start = picked ? picked.start_ms / 1000 : Number(range.start)
  const end = picked ? picked.end_ms / 1000 : Number(range.end)
  const missing = mode === "clip" ? !clipId : mode === "video" && (!videoId || candidates.isLoading || end <= start)
  const url = mode === "text" ? prompt.match(/https?:\/\/[^\s<>"]+/i)?.[0].replace(/[.,;!?)]+$/, "") : undefined

  const create = useMutation({
    mutationFn: (manual: boolean) => postAction("", {
      prompt: url ? prompt.replace(url, "").trim() : prompt,
      url, manual, page_count: count, editorial_style: style,
      ...(mode === "clip" && { clip_id: clipId }),
      ...(mode === "video" && { video_id: videoId, start_ms: Math.round(start * 1000), end_ms: Math.round(end * 1000) }),
    }),
    onSuccess: post => {
      cache.invalidateQueries({ queryKey: ["posts"], exact: true })
      cache.setQueryData(["posts", post.id], post)
      navigate(`/posts/${post.id}`)
    },
  })

  return (
    <Card className="mt-7 p-4 sm:p-6">
      <fieldset disabled={create.isPending} className="min-w-0 space-y-5">
        <div className="flex flex-wrap gap-1.5">
          {modes.map(({ id, label, icon: Icon }) => (
            <Button key={id} variant="ghost" aria-pressed={mode === id}
              className={cn("px-2.5 text-xs sm:text-sm", mode === id && "bg-ink text-white hover:bg-ink hover:text-white")}
              onClick={() => { setMode(id); create.reset() }}>
              <Icon className="size-4" /> {label}
            </Button>
          ))}
        </div>
        {mode === "video" && <>
          <label className="block text-sm font-semibold">Library video
            <select className="field mt-2 font-normal" value={videoId} onChange={event => {
              setVideoId(event.target.value)
              setChoice("")
              setRange({ start: "0", end: "30" })
            }}>
              <option value="">Select a video…</option>
              {videos.data?.map(item => <option key={item.id} value={item.id}>{item.title || item.youtube_url}</option>)}
            </select>
          </label>
          {videos.error && <InlineNotice tone="error" message={videos.error.message} />}
          {videoId && <label className="block text-sm font-semibold">Excerpt {selected?.duration_seconds ? `· ${formatTimestamp(selected.duration_seconds * 1000)} total` : ""}
            <select className="field mt-2 font-normal" value={picked?.id ?? "custom"} onChange={event => setChoice(event.target.value)}>
              {candidates.data?.map(item => <option key={item.id} value={item.id}>
                {formatTimestamp(item.start_ms)} – {formatTimestamp(item.end_ms)} · {item.title}
              </option>)}
              <option value="custom">Custom range</option>
            </select>
          </label>}
          {videoId && !picked && <div className="grid grid-cols-2 gap-3">
            {(["start", "end"] as const).map(key => <label key={key} className="text-sm capitalize">{key} (seconds)
              <input className="field mt-1" type="number" min="0" step="0.001" value={range[key]}
                onChange={event => setRange({ ...range, [key]: event.target.value })} />
            </label>)}
          </div>}
        </>}
        {mode === "clip" && <label className="block text-sm font-semibold">Finished clip
          <select className="field mt-2 font-normal" value={clipId} onChange={event => setClipId(event.target.value)}>
            <option value="">Select a clip…</option>
            {clips.data?.filter(item => item.status === "ready").map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
          {clips.error && <InlineNotice tone="error" message={clips.error.message} />}
        </label>}
        <label className="block text-sm font-semibold">
          {mode === "text" ? "What should the post cover?" : "Writing instructions (optional)"}
          <textarea className="field mt-2 min-h-28 resize-y leading-6 font-normal" maxLength={20000}
            placeholder={mode === "text" ? "Paste a public article link, an excerpt or an idea. Try “Write a short headline in Albanian and explain what changes for residents.”" : "Choose a focus, tone or language…"}
            value={prompt} onChange={event => setPrompt(event.target.value)} />
        </label>
        {url && <p className="break-all text-xs text-slate-500">Article · {url}</p>}
        <EditorialStyleSelect value={style} onChange={setStyle} />
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-sm font-semibold">
            Pages
            <select className="field w-auto py-2 font-normal" value={count} onChange={event => setCount(Number(event.target.value))}>
              <option value={1}>1 · Single post</option>
              {Array.from({ length: 19 }, (_, i) => <option key={i} value={i + 2}>{i + 2} · Carousel</option>)}
            </select>
          </label>
          <Button disabled={missing || (mode === "text" && !prompt.trim()) || create.isPending} onClick={() => create.mutate(false)}>
            {create.isPending ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />}
            {create.isPending ? "Preparing post…" : count > 1 ? "Generate carousel" : "Generate post"}
          </Button>
          <Button variant="secondary" disabled={missing || create.isPending} onClick={() => create.mutate(true)}>
            Write manually
          </Button>
          <span className="text-xs text-slate-500 sm:ml-auto">{mode === "video" ? "The first preview may need to download the video." : "Generation uses your configured AI provider."}</span>
        </div>
        {create.error && <InlineNotice tone="error" message={create.error.message} />}
      </fieldset>
    </Card>
  )
}
