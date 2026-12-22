import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Download, ExternalLink, FolderOpen, Trash2 } from "lucide-react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { api } from "../api/client"
import { InlineNotice } from "../components/InlineNotice"
import { Badge } from "../components/ui/Badge"
import { Button } from "../components/ui/Button"
import { Card } from "../components/ui/Card"
import { ConfirmDialog } from "../components/ui/ConfirmDialog"
import { formatBytes, formatTimestamp } from "../lib/utils"
import type { Clip, Video } from "../types"

export function ClipDetailPage() {
  const { clipId = "" } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const clip = useQuery({ queryKey: ["clip", clipId], queryFn: () => api<Clip>(`/clips/${clipId}`), refetchInterval: (query) => ["queued", "rendering"].includes(query.state.data?.status ?? "") ? 2500 : false })
  const video = useQuery({ queryKey: ["video", clip.data?.video_id], queryFn: () => api<Video>(`/videos/${clip.data!.video_id}`), enabled: Boolean(clip.data?.video_id) })
  const openFolder = useMutation({ mutationFn: () => api(`/clips/${clipId}/open`, { method: "POST" }) })
  const remove = useMutation({ mutationFn: () => api(`/clips/${clipId}`, { method: "DELETE" }), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["clips"] }); queryClient.invalidateQueries({ queryKey: ["drafts"] }); navigate("/clips") } })
  if (!clip.data) return <div className="p-10 text-sm text-slate-500">{clip.isLoading ? "Loading clip…" : clip.error?.message ?? "Clip not found."}</div>
  const item = clip.data
  return <div className="mx-auto max-w-6xl px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10"><Link to="/clips" className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-ink"><ArrowLeft className="size-4" /> Back to clips</Link><div className="mt-6 grid gap-6 lg:grid-cols-[minmax(300px,420px)_1fr]"><Card className="overflow-hidden bg-ink p-3">{item.status === "ready" ? <video controls className="aspect-[9/16] w-full rounded-xl bg-black" src={`/api/v1/clips/${item.id}/file`} /> : <div className="grid aspect-[9/16] place-items-center rounded-xl bg-slate-800 text-center text-sm text-slate-300"><div><Badge>{item.status}</Badge><p className="mt-3">Your render is processing locally.</p></div></div>}</Card><div><div className="flex items-center gap-2"><Badge>{item.status}</Badge><Badge>{item.framing_mode.replace("_", " ")}</Badge></div><h1 className="page-title mt-4">{item.title}</h1><Link to={`/videos/${item.video_id}`} className="mt-2 inline-flex items-center gap-1 text-sm text-coral">{video.data?.title ?? "Source video"} <ExternalLink className="size-3.5" /></Link>{item.error_message && <div className="mt-5"><InlineNotice tone="error" message={item.error_message} /></div>}<Card className="mt-6 divide-y"><div className="grid grid-cols-2 gap-4 p-5 text-sm"><div><p className="text-xs text-slate-400">Source timestamps</p><p className="mt-1 font-semibold">{formatTimestamp(item.start_ms)} → {formatTimestamp(item.end_ms)}</p></div><div><p className="text-xs text-slate-400">File size</p><p className="mt-1 font-semibold">{formatBytes(item.file_size_bytes)}</p></div></div><div className="p-5"><p className="text-xs text-slate-400">Caption</p><p className="mt-2 text-sm leading-6 text-slate-600">{item.caption || "No caption"}</p></div><div className="grid grid-cols-2 gap-4 p-5 text-sm"><p><span className="text-slate-400">Subtitles</span><br/><strong>{item.subtitle_enabled ? "Burned in" : "Off"}</strong></p><p><span className="text-slate-400">Logo</span><br/><strong>{item.logo_enabled ? "Enabled" : "Off"}</strong></p></div></Card><div className="mt-6 flex flex-wrap gap-2">{item.status === "ready" && <><Link className="rounded-xl border bg-white px-4 py-2 text-sm font-semibold" to={item.post_id ? `/posts/${item.post_id}` : `/posts?clip=${item.id}`}>{item.post_id ? "Open post" : "Create post"}</Link><a href={`/api/v1/clips/${item.id}/file?download=true`}><Button variant="secondary"><Download className="size-4" /> Download MP4</Button></a><Button variant="secondary" onClick={() => openFolder.mutate()}><FolderOpen className="size-4" /> Open in folder</Button></>}<ConfirmDialog trigger={<Button variant="ghost"><Trash2 className="size-4" /> Delete clip</Button>} title="Delete this clip?" description="The generated MP4, clip record and local Instagram draft or publishing history will be removed. Published Reels stay on Instagram. The source video and transcript remain available." onConfirm={() => remove.mutateAsync().then(() => undefined)} /></div></div></div></div>
}

