import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"

export function EmptyState({ icon: Icon, title, description, action }: { icon: LucideIcon; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-5 py-16 text-center">
      <span className="grid size-12 place-items-center rounded-2xl bg-slate-100 text-slate-500"><Icon className="size-5" /></span>
      <p className="mt-4 text-sm font-semibold">{title}</p>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

