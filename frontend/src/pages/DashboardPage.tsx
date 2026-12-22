import { useQuery } from "@tanstack/react-query"
import { ArrowRight, Bot, Clapperboard, HardDrive, Plus, Video } from "lucide-react"
import { Link } from "react-router-dom"

import { api } from "../api/client"
import { Badge } from "../components/ui/Badge"
import { Card } from "../components/ui/Card"
import { formatBytes, formatDuration } from "../lib/utils"
import type { AIStatus, Clip, SystemStatus, Video as VideoType } from "../types"

export function DashboardPage() {
  const system = useQuery({ queryKey: ["system"], queryFn: () => api<SystemStatus>("/system/status"), refetchInterval: 4000 })
  const ai = useQuery({ queryKey: ["ai-status"], queryFn: () => api<AIStatus>("/ai/status"), staleTime: 30_000 })
  const videos = useQuery({ queryKey: ["videos"], queryFn: () => api<VideoType[]>("/videos") })
  const clips = useQuery({ queryKey: ["clips"], queryFn: () => api<Clip[]>("/clips") })
  const metrics = [
    { label: "Videos", value: system.data?.videos ?? 0, icon: Video, detail: "source library" },
    { label: "Generated clips", value: system.data?.generated_clips ?? 0, icon: Clapperboard, detail: "ready to publish" },
    { label: "Jobs running", value: system.data?.running_jobs ?? 0, icon: Bot, detail: "local processing" },
    { label: "Disk usage", value: formatBytes(system.data?.disk_usage_bytes), icon: HardDrive, detail: "media + database" },
  ]

  return (
    <div className="mx-auto max-w-[1500px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      <header className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Production overview</p>
          <h1 className="page-title mt-2">Turn long-form video into clear, useful clips.</h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600">A private workspace for extracting faithful short-form moments from media your team owns.</p>
        </div>
        <Link to="/videos/new" className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-coral px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#d94f27]">
          <Plus className="size-4" /> Add YouTube Video
        </Link>
      </header>

      <section className="mt-9 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon, detail }) => (
          <Card key={label} className="p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-slate-500">{label}</p>
              <span className="grid size-9 place-items-center rounded-xl bg-slate-100 text-slate-600"><Icon className="size-4" /></span>
            </div>
            <p className="mt-5 text-3xl font-semibold tracking-[-0.04em]">{value}</p>
            <p className="mt-1 text-xs text-slate-400">{detail}</p>
          </Card>
        ))}
      </section>

      <section className="mt-5 grid gap-5 xl:grid-cols-[1.35fr_0.65fr]">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b px-5 py-4">
            <div><p className="text-sm font-semibold">Recent videos</p><p className="mt-0.5 text-xs text-slate-500">Your latest source material</p></div>
            <Link to="/videos" className="flex items-center gap-1 text-xs font-semibold text-coral">View all <ArrowRight className="size-3.5" /></Link>
          </div>
          <div className="divide-y">
            {videos.data?.slice(0, 4).map((video) => (
              <Link key={video.id} to={`/videos/${video.id}`} className="flex items-center gap-4 px-5 py-4 transition hover:bg-slate-50/70">
                <div className="h-14 w-24 overflow-hidden rounded-xl bg-slate-100">
                  {video.thumbnail_url ? <img src={video.thumbnail_url} alt="" className="h-full w-full object-cover" /> : <div className="grid h-full place-items-center"><Video className="size-5 text-slate-400" /></div>}
                </div>
                <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{video.title ?? "Retrieving video details…"}</p><p className="mt-1 truncate text-xs text-slate-500">{video.channel_name ?? "YouTube"} · {formatDuration(video.duration_seconds)}</p></div>
                <Badge>{video.status}</Badge>
              </Link>
            ))}
            {!videos.data?.length && <div className="px-5 py-12 text-center text-sm text-slate-500">Add a permitted YouTube video to begin.</div>}
          </div>
        </Card>

        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1">
          <Card className="p-5">
            <div className="flex items-center justify-between"><p className="eyebrow">AI engine</p><Badge>{ai.data?.status ?? "checking"}</Badge></div>
            <p className="mt-4 text-lg font-semibold">{ai.data ? { codex: "Codex", claude: "Claude CLI", mock: "Mock" }[ai.data.provider] : "AI provider"}</p>
            <p className="mt-2 text-sm leading-6 text-slate-500">{ai.data?.message ?? "Checking your AI connection…"}</p>
            <Link to="/settings" className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-coral">Connection settings <ArrowRight className="size-3.5" /></Link>
          </Card>
          <Card className="p-5">
            <div className="flex items-center justify-between"><p className="eyebrow">Latest output</p><Clapperboard className="size-4 text-slate-400" /></div>
            {clips.data?.[0] ? <><p className="mt-4 line-clamp-2 text-sm font-semibold">{clips.data[0].title}</p><p className="mt-2 text-xs text-slate-500">{formatDuration(clips.data[0].duration_ms / 1000)} · {clips.data[0].framing_mode.replace("_", " ")}</p><Link to={`/clips/${clips.data[0].id}`} className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-coral">Open clip <ArrowRight className="size-3.5" /></Link></> : <p className="mt-4 text-sm leading-6 text-slate-500">Rendered clips will appear here.</p>}
          </Card>
        </div>
      </section>
    </div>
  )
}

