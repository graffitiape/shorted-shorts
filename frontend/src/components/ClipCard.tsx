import { Clapperboard, Clock3 } from "lucide-react"
import { Link } from "react-router-dom"

import { formatDuration } from "../lib/utils"
import type { Clip } from "../types"
import { Badge } from "./ui/Badge"
import { Card } from "./ui/Card"

export function ClipCard({ clip }: { clip: Clip }) {
  return <Link to={`/clips/${clip.id}`}><Card className="group h-full overflow-hidden transition hover:-translate-y-0.5 hover:border-coral/30"><div className="grid aspect-[9/12] place-items-center bg-gradient-to-b from-ink to-slate-700"><span className="grid size-14 place-items-center rounded-2xl bg-white/10 text-white"><Clapperboard className="size-6" /></span></div><div className="p-4"><div className="flex items-start justify-between gap-3"><p className="line-clamp-2 text-sm font-semibold leading-5">{clip.title}</p><Badge className="shrink-0">{clip.status}</Badge></div><div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400"><Clock3 className="size-3.5" /> {formatDuration(clip.duration_ms / 1000)} · {clip.framing_mode.replace("_", " ")}</div></div></Card></Link>
}

