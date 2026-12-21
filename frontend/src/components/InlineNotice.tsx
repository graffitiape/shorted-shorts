import { AlertCircle, CheckCircle2, Info } from "lucide-react"

import { cn } from "../lib/utils"

export function InlineNotice({ message, tone = "info" }: { message: string; tone?: "info" | "error" | "success" }) {
  const Icon = tone === "error" ? AlertCircle : tone === "success" ? CheckCircle2 : Info
  return (
    <div className={cn(
      "flex items-start gap-2 rounded-xl px-3.5 py-3 text-sm",
      tone === "error" && "bg-red-50 text-red-700",
      tone === "success" && "bg-emerald-50 text-emerald-700",
      tone === "info" && "bg-sky-50 text-sky-700",
    )}>
      <Icon className="mt-0.5 size-4 shrink-0" />
      <span>{message}</span>
    </div>
  )
}

