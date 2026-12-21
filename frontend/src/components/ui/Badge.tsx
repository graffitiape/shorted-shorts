import type { HTMLAttributes } from "react"

import { cn } from "../../lib/utils"

const statuses: Record<string, string> = {
  ready: "bg-emerald-50 text-emerald-700 ring-emerald-600/10",
  succeeded: "bg-emerald-50 text-emerald-700 ring-emerald-600/10",
  failed: "bg-red-50 text-red-700 ring-red-600/10",
  connected: "bg-emerald-50 text-emerald-700 ring-emerald-600/10",
  running: "bg-amber-50 text-amber-700 ring-amber-600/10",
  queued: "bg-sky-50 text-sky-700 ring-sky-600/10",
  analyzing: "bg-violet-50 text-violet-700 ring-violet-600/10",
}

export function Badge({ className, children, ...props }: HTMLAttributes<HTMLSpanElement>) {
  const key = typeof children === "string" ? children.toLowerCase() : ""
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize ring-1 ring-inset",
        statuses[key] ?? "bg-slate-100 text-slate-600 ring-slate-500/10",
        className,
      )}
      {...props}
    >
      {children}
    </span>
  )
}

