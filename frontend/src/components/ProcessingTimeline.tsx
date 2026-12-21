import { Check, Circle, LoaderCircle } from "lucide-react"

import { cn } from "../lib/utils"

const stages = [
  { key: "fetching_metadata", label: "Metadata retrieved" },
  { key: "retrieving_transcript", label: "Captions or transcript retrieved" },
  { key: "analyzing", label: "Transcript analyzed" },
  { key: "ready", label: "Ready" },
]
const ordering = ["pending", "fetching_metadata", "retrieving_transcript", "transcribing", "analyzing", "ready"]

export function ProcessingTimeline({ status }: { status: string }) {
  const current = ordering.indexOf(status)
  return (
    <div className="grid gap-3 sm:grid-cols-4">
      {stages.map((stage) => {
        const index = ordering.indexOf(stage.key)
        const done = current > index || status === "ready"
        const active = current === index || (stage.key === "retrieving_transcript" && status === "transcribing")
        const Icon = done ? Check : active ? LoaderCircle : Circle
        return <div key={stage.key} className={cn("flex items-center gap-2 text-xs font-medium text-slate-400", (done || active) && "text-ink")}><span className={cn("grid size-6 place-items-center rounded-full border", done && "border-emerald-200 bg-emerald-50 text-emerald-600", active && "border-coral/30 bg-coral/10 text-coral")}><Icon className={cn("size-3.5", active && "animate-spin")} /></span>{stage.label}</div>
      })}
    </div>
  )
}

