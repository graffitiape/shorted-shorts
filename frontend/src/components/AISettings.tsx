import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Bot, RefreshCw } from "lucide-react"

import { api } from "../api/client"
import type { AIStatus } from "../types"
import { InlineNotice } from "./InlineNotice"
import { Badge } from "./ui/Badge"
import { Button } from "./ui/Button"
import { Card } from "./ui/Card"

const options = { codex: "Codex", claude: "Claude CLI" } as const

export function AISettings() {
  const cache = useQueryClient()
  const status = useQuery({ queryKey: ["ai-status"], queryFn: () => api<AIStatus>("/ai/status") })
  const action = useMutation({
    mutationFn: (provider: keyof typeof options | "check") => provider === "check"
      ? api<AIStatus>("/ai/check", { method: "POST" })
      : api<AIStatus>("/ai/provider", {
          method: "PUT", headers: { "X-Media-Hub": "settings" }, body: JSON.stringify({ provider }),
        }),
    onMutate: () => cache.cancelQueries({ queryKey: ["ai-status"] }),
    onSuccess: (data, action) => {
      cache.setQueryData(["ai-status"], data)
      if (action !== "check") cache.removeQueries({ queryKey: ["subtitle-grammar"] })
    },
  })
  const current = status.data
  const active = action.isPending && action.variables !== "check" ? action.variables : current?.provider
  const error = action.error || status.error

  return (
    <Card className="space-y-4 p-5 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-xl bg-violet-50 text-violet-600"><Bot className="size-5" /></span>
          <div>
            <h2 className="text-lg font-semibold">AI provider</h2>
            <p className="text-sm text-slate-500">Used for new posts, prompt edits, clip suggestions and summaries.</p>
          </div>
        </div>
        <Badge>{action.isPending ? "checking" : current?.status ?? "checking"}</Badge>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {active === "mock" ? <span>Offline test mode</span> :
          <div className="flex gap-1 rounded-xl bg-slate-100 p-1" role="group" aria-label="AI provider">
            {(Object.keys(options) as (keyof typeof options)[]).map(key =>
              <Button key={key} variant={key === active ? "primary" : "ghost"}
                aria-pressed={key === active} disabled={action.isPending || status.isLoading}
                onClick={() => { if (active !== key) action.mutate(key) }}>
                {options[key]}
              </Button>)}
          </div>}
        <Button variant="secondary" onClick={() => action.mutate("check")} disabled={!current || action.isPending}>
          <RefreshCw className={action.isPending ? "size-4 animate-spin" : "size-4"} />
          Check connection
        </Button>
      </div>
      <div role="status" className="text-sm text-slate-600">
        {action.isPending ? "Checking connection…" : current?.message}
        {!action.isPending && current?.cli_version && <span className="ml-2 text-xs text-slate-500">{current.cli_version}</span>}
      </div>
      {error && <InlineNotice tone="error" message={error.message} />}
      {active !== "mock" && <p className="text-xs leading-5 text-slate-500">
        Changes are saved immediately. The selected CLI receives your prompts and source text.
        Checking the connection sends a small test request.
      </p>}
    </Card>
  )
}
