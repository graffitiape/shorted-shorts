import { Clapperboard, Clock3 } from "lucide-react"
import { Link } from "react-router-dom"

import { formatDuration } from "../lib/utils"
import type { Clip } from "../types"
import { Badge } from "./ui/Badge"
import { Card } from "./ui/Card"

export function ClipCard({ clip }: { clip: Clip }) {
  return (
    <Card className="group flex h-full min-w-0 flex-col overflow-hidden transition hover:-translate-y-0.5 hover:border-coral/30">
      <Link className="flex-1" to={`/clips/${clip.id}`}>
        <div className="grid aspect-[9/12] place-items-center bg-gradient-to-b from-ink to-slate-700">
          <span className="grid size-14 place-items-center rounded-2xl bg-white/10 text-white"><Clapperboard className="size-6" /></span>
        </div>
        <div className="p-4">
          <div className="flex items-start justify-between gap-3">
            <p className="line-clamp-2 break-words text-sm font-semibold leading-5">{clip.title}</p>
            <Badge className="shrink-0">{clip.status}</Badge>
          </div>
          <div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400">
            <Clock3 className="size-3.5" /> {formatDuration(clip.duration_ms / 1000)} · {clip.framing_mode.replace("_", " ")}
          </div>
        </div>
      </Link>
      {clip.status === "ready" && <div className="grid gap-2 px-4 pb-4">
          <Link to={clip.post_id ? `/posts/${clip.post_id}` : `/posts?clip=${clip.id}`} className="rounded-xl border bg-white px-3 py-2 text-center text-xs font-semibold hover:bg-slate-50">{clip.post_id ? "Open post" : "Create post"}</Link></div>}
    </Card>
  )
}
