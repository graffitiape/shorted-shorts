import { ArrowRight, Clapperboard } from "lucide-react"
import { Link } from "react-router-dom"

import { formatDuration } from "../lib/utils"
import type { Clip } from "../types"
import { Badge } from "./ui/Badge"

export function GeneratedClipRow({ clip }: { clip: Clip }) {
  return <Link to={`/clips/${clip.id}`} className="flex items-center gap-4 border-b px-5 py-4 last:border-0 hover:bg-slate-50"><span className="grid size-11 place-items-center rounded-xl bg-coral/10 text-coral"><Clapperboard className="size-5" /></span><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{clip.title}</p><p className="mt-1 text-xs text-slate-500">{formatDuration(clip.duration_ms / 1000)} · {clip.framing_mode.replace("_", " ")}</p></div><Badge>{clip.status}</Badge><ArrowRight className="size-4 text-slate-400" /></Link>
}

