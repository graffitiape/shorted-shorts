import { useMutation } from "@tanstack/react-query"
import { ArrowLeft, CheckCircle2, ShieldCheck, Youtube } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"

import { api } from "../api/client"
import { InlineNotice } from "../components/InlineNotice"
import { Button } from "../components/ui/Button"
import { Card } from "../components/ui/Card"
import type { Video } from "../types"

export function AddVideoPage() {
  const navigate = useNavigate()
  const [url, setUrl] = useState("")
  const [rights, setRights] = useState(false)
  const create = useMutation({
    mutationFn: () => api<Video>("/videos", { method: "POST", body: JSON.stringify({ youtube_url: url, rights_confirmed: rights }) }),
    onSuccess: (video) => navigate(`/videos/${video.id}`),
  })
  return (
    <div className="mx-auto max-w-3xl px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      <Link to="/videos" className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-ink"><ArrowLeft className="size-4" /> Back to videos</Link>
      <div className="mt-8"><p className="eyebrow">New source</p><h1 className="page-title mt-2">Add a YouTube video</h1><p className="mt-3 text-sm leading-6 text-slate-600">Media Hub will retrieve captions when available, then fall back to local transcription.</p></div>
      <Card className="mt-8 p-6 md:p-8">
        <form onSubmit={(event) => { event.preventDefault(); create.mutate() }}>
          <label htmlFor="youtube-url" className="text-sm font-semibold">YouTube URL</label>
          <div className="relative mt-2"><Youtube className="absolute left-3.5 top-1/2 size-5 -translate-y-1/2 text-red-500" /><input id="youtube-url" type="url" required value={url} onChange={(event) => setUrl(event.target.value)} className="field h-12 pl-11" placeholder="https://www.youtube.com/watch?v=…" /></div>
          <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-xl border bg-slate-50 p-4">
            <input type="checkbox" checked={rights} onChange={(event) => setRights(event.target.checked)} className="mt-0.5 size-4 accent-coral" />
            <span><span className="block text-sm font-semibold">I own this video or have permission to process and republish it.</span><span className="mt-1 block text-xs leading-5 text-slate-500">Rights confirmation is required before any media is processed.</span></span>
          </label>
          {create.error && <div className="mt-4"><InlineNotice tone="error" message={create.error.message} /></div>}
          <div className="mt-6 flex items-center justify-between gap-4"><div className="flex items-center gap-2 text-xs text-slate-500"><ShieldCheck className="size-4 text-emerald-600" /> Processed locally</div><Button type="submit" size="lg" disabled={!url || !rights || create.isPending}>{create.isPending ? "Adding video…" : <><CheckCircle2 className="size-4" /> Process Video</>}</Button></div>
        </form>
      </Card>
    </div>
  )
}

