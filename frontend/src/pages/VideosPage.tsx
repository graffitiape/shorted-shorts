import { useQuery } from "@tanstack/react-query"
import { Plus, Search, Video } from "lucide-react"
import { useState } from "react"
import { Link } from "react-router-dom"

import { api } from "../api/client"
import { EmptyState } from "../components/EmptyState"
import { PageHeader } from "../components/PageHeader"
import { VideoCard } from "../components/VideoCard"
import type { Video as VideoType } from "../types"

export function VideosPage() {
  const [search, setSearch] = useState("")
  const query = useQuery({ queryKey: ["videos"], queryFn: () => api<VideoType[]>("/videos"), refetchInterval: 5000 })
  const filtered = query.data?.filter((video) => `${video.title} ${video.channel_name} ${video.summary} ${video.topics.join(" ")}`.toLowerCase().includes(search.toLowerCase())) ?? []
  return (
    <div className="mx-auto max-w-[1500px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      <PageHeader eyebrow="Source library" title="Videos" description="Approved YouTube media, timestamped transcripts, and extracted moments." action={<Link to="/videos/new" className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-coral px-4 text-sm font-semibold text-white"><Plus className="size-4" /> Add video</Link>} />
      <div className="relative mt-8 max-w-md"><Search className="absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><input className="field pl-10" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search titles, channels, summaries, topics…" /></div>
      {filtered.length ? <div className="mt-5 grid gap-5 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">{filtered.map((video) => <VideoCard key={video.id} video={video} />)}</div> : <div className="mt-5 rounded-2xl border bg-paper"><EmptyState icon={Video} title={search ? "No matching videos" : "No videos yet"} description={search ? "Try a different search term." : "Add a public or unlisted YouTube video that you own or have permission to use."} /></div>}
    </div>
  )
}

