import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Clapperboard, FileText, RefreshCw, Sparkles, Trash2, Video as VideoIcon } from "lucide-react"
import { useMemo } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { api } from "../api/client"
import { CandidateCard } from "../components/CandidateCard"
import { DeleteVideoDialog } from "../components/DeleteVideoDialog"
import { EmptyState } from "../components/EmptyState"
import { GeneratedClipRow } from "../components/GeneratedClipRow"
import { InlineNotice } from "../components/InlineNotice"
import { ProcessingTimeline } from "../components/ProcessingTimeline"
import { TranscriptPanel } from "../components/TranscriptPanel"
import { Badge } from "../components/ui/Badge"
import { Button } from "../components/ui/Button"
import { Card } from "../components/ui/Card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/Tabs"
import { prepareTranscript } from "../lib/transcriptSelection"
import { formatDuration } from "../lib/utils"
import type { Candidate, Clip, TranscriptSegment, Video } from "../types"

const activeStatuses = new Set(["pending", "fetching_metadata", "retrieving_transcript", "transcribing", "analyzing"])

export function VideoDetailPage() {
  const { videoId = "" } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const video = useQuery({ queryKey: ["video", videoId], queryFn: () => api<Video>(`/videos/${videoId}`), refetchInterval: (query) => activeStatuses.has(query.state.data?.status ?? "") ? 2500 : false })
  const transcript = useQuery({ queryKey: ["transcript", videoId], queryFn: () => api<TranscriptSegment[]>(`/videos/${videoId}/transcript`), refetchInterval: activeStatuses.has(video.data?.status ?? "") ? 3000 : false })
  const segments = useMemo(() => prepareTranscript(transcript.data ?? []), [transcript.data])
  const candidates = useQuery({ queryKey: ["candidates", videoId], queryFn: () => api<Candidate[]>(`/videos/${videoId}/candidates`), refetchInterval: activeStatuses.has(video.data?.status ?? "") ? 3000 : false })
  const clips = useQuery({ queryKey: ["clips"], queryFn: () => api<Clip[]>("/clips"), refetchInterval: 3000 })
  const analyze = useMutation({ mutationFn: () => api(`/videos/${videoId}/analyze`, { method: "POST" }), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["video", videoId] }); queryClient.invalidateQueries({ queryKey: ["candidates", videoId] }) } })
  if (video.isLoading) return <div className="p-10 text-sm text-slate-500">Loading video…</div>
  if (!video.data) return <div className="p-10"><InlineNotice tone="error" message={video.error?.message ?? "Video not found."} /></div>
  const item = video.data
  const videoClips = clips.data?.filter((clip) => clip.video_id === videoId) ?? []
  return (
    <div className="mx-auto max-w-[1500px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      <Link to="/videos" className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-ink"><ArrowLeft className="size-4" /> Back to videos</Link>
      <Card className="mt-6 overflow-hidden">
        <div className="grid md:grid-cols-[320px_1fr]"><div className="aspect-video bg-slate-100 md:aspect-auto">{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" className="h-full w-full object-cover" /> : <div className="grid h-full min-h-40 place-items-center"><VideoIcon className="size-8 text-slate-400" /></div>}</div><div className="p-5 md:p-7"><div className="flex flex-wrap items-center justify-between gap-3"><div className="flex flex-wrap items-center gap-2"><Badge>{item.status}</Badge>{item.transcript_source && <Badge>{item.transcript_source.replace("_", " ")}</Badge>}</div><div className="flex flex-wrap items-center gap-2">
          <Link to={`/posts?video=${item.id}`} className="rounded-xl bg-coral px-3 py-2 text-xs font-semibold text-white">Create post</Link>
          <DeleteVideoDialog video={item} onDeleted={() => navigate("/videos")} trigger={<Button variant="ghost" size="sm" className="text-red-600 hover:bg-red-50 hover:text-red-700"><Trash2 className="size-3.5" /> Delete video</Button>} /></div></div><h1 className="mt-4 text-2xl font-semibold tracking-[-0.03em] md:text-3xl">{item.title ?? "Retrieving video details…"}</h1><p className="mt-2 text-sm text-slate-500">{item.channel_name ?? "YouTube"} · {formatDuration(item.duration_seconds)}</p>{item.summary && <p className="mt-4 max-w-3xl text-sm leading-6 text-slate-600">{item.summary}</p>}{item.topics.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{item.topics.map((topic) => <span key={topic} className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] text-slate-600">{topic}</span>)}</div>}</div></div>
        {activeStatuses.has(item.status) && <div className="border-t p-5"><ProcessingTimeline status={item.status} /></div>}
      </Card>
      {item.error_message && <div className="mt-5"><InlineNotice tone={item.status === "failed" ? "error" : "info"} message={item.error_message} /></div>}
      <Tabs defaultValue="suggested" className="mt-7">
        <div className="flex flex-wrap items-center justify-between gap-3"><TabsList><TabsTrigger value="suggested">Suggested Clips</TabsTrigger><TabsTrigger value="transcript">Transcript</TabsTrigger><TabsTrigger value="generated">Generated Clips</TabsTrigger></TabsList>{transcript.data?.length ? <Button variant="secondary" size="sm" onClick={() => analyze.mutate()} disabled={analyze.isPending}><RefreshCw className="size-3.5" /> Analyze again</Button> : null}</div>
        <TabsContent value="suggested"><div className="grid gap-4 xl:grid-cols-2">{candidates.data?.map((candidate) => <CandidateCard key={candidate.id} candidate={candidate} segments={segments} />)}</div>{!candidates.data?.length && <Card><EmptyState icon={Sparkles} title={activeStatuses.has(item.status) ? "Analysis in progress" : "No suggestions yet"} description={activeStatuses.has(item.status) ? "Reviewing the timestamped transcript. This page will update automatically." : "You can retry analysis or create a manual candidate from the transcript."} /></Card>}</TabsContent>
        <TabsContent value="transcript">{transcript.data?.length ? <TranscriptPanel videoId={videoId} segments={segments} /> : <Card><EmptyState icon={FileText} title="Transcript not ready" description="Captions are being retrieved, or the video is being transcribed locally." /></Card>}</TabsContent>
        <TabsContent value="generated"><Card className="overflow-hidden">{videoClips.map((clip) => <GeneratedClipRow key={clip.id} clip={clip} />)}{!videoClips.length && <EmptyState icon={Clapperboard} title="No generated clips" description="Review a candidate and queue a render. Progress survives browser refreshes." />}</Card></TabsContent>
      </Tabs>
    </div>
  )
}
