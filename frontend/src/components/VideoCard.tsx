import { Clock3, Trash2, Video as VideoIcon } from "lucide-react"
import { Link } from "react-router-dom"

import type { Video } from "../types"
import { formatDuration } from "../lib/utils"
import { DeleteVideoDialog } from "./DeleteVideoDialog"
import { Badge } from "./ui/Badge"
import { Button } from "./ui/Button"
import { Card } from "./ui/Card"

export function VideoCard({ video }: { video: Video }) {
  return (
    <Card className="group relative h-full overflow-hidden transition hover:-translate-y-0.5 hover:border-coral/30">
      <Link to={`/videos/${video.id}`} className="block h-full">
        <div className="aspect-video overflow-hidden bg-slate-100">
          {video.thumbnail_url ? <img src={video.thumbnail_url} alt="" className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.02]" /> : <div className="grid h-full place-items-center"><VideoIcon className="size-7 text-slate-400" /></div>}
        </div>
        <div className="p-4">
          <div className="flex items-start justify-between gap-3">
            <p className="line-clamp-2 text-sm font-semibold leading-5">{video.title ?? "Retrieving video details…"}</p>
            <Badge className="shrink-0">{video.status}</Badge>
          </div>
          <p className="mt-2 truncate text-xs text-slate-500">{video.channel_name ?? "YouTube"}</p>
          <div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400"><Clock3 className="size-3.5" />{formatDuration(video.duration_seconds)}</div>
        </div>
      </Link>
      <DeleteVideoDialog
        video={video}
        trigger={<Button variant="secondary" size="icon" className="absolute right-3 top-3 z-10 size-9 bg-white/95 shadow-sm" aria-label={`Delete ${video.title ?? "video"}`}><Trash2 className="size-4" /></Button>}
      />
    </Card>
  )
}
