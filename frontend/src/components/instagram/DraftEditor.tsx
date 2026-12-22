import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowUpRight, Instagram, LoaderCircle, RefreshCw, Save, Trash2 } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"

import { instagram, type Draft, type InstagramAccount } from "../../api/instagram"
import { InlineNotice } from "../InlineNotice"
import { Badge } from "../ui/Badge"
import { Button } from "../ui/Button"
import { Card } from "../ui/Card"
import { ConfirmDialog } from "../ui/ConfirmDialog"

type Action = "save" | "discard" | "publish" | "check"

export function DraftEditor({ draft, account }: { draft: Draft; account?: InstagramAccount }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const [edit, setEdit] = useState<{ revision: string; caption: string } | null>(null)
  const editable = draft.status === "draft" || draft.status === "failed"
  const caption = editable && edit ? edit.caption : draft.caption
  const count = Array.from(caption).length
  const dirty = caption !== draft.caption
  const stale = dirty && edit?.revision !== draft.revision
  const publishing = ["queued", "submitting"].includes(draft.status)
  const action = useMutation({
    mutationFn: async (name: Action) => {
      const path = `/drafts/${draft.clip_id}`
      const revision = draft.revision
      if (name === "save") return instagram<Draft>(path, "PATCH", { revision, caption })
      if (name === "discard") return instagram<void>(path, "DELETE", { revision })
      if (name === "check") return instagram<Draft>(`${path}/check`, "POST", { revision })
      return instagram<Draft>(`${path}/publish`, "POST", { revision, account_id: account?.account_id, confirm: "publish" })
    },
    onSuccess: (updated, name) => {
      client.setQueryData<Draft[]>(["drafts"], items => items?.flatMap(item =>
        item.clip_id !== draft.clip_id ? [item] : updated ? [updated] : []))
      setEdit(null)
      if (name === "discard") navigate("/drafts", { replace: true })
    },
    onSettled: () => client.invalidateQueries({ queryKey: ["drafts"] }),
  })

  return (
    <Card className="grid min-w-0 gap-6 p-5 md:p-6 lg:grid-cols-[minmax(200px,32%)_minmax(0,1fr)]">
      <video controls playsInline preload="metadata" className="aspect-[9/16] w-full max-w-[245px] justify-self-center rounded-xl bg-ink lg:max-w-none"
        src={`/api/v1/clips/${draft.clip_id}/file`} aria-label="Reel preview" />
      <div className="min-w-0 space-y-5">
        <div>
          <div className="flex items-center justify-between gap-2">
            <Badge>{draft.status}</Badge>
            <Link to={`/clips/${draft.clip_id}`} className="inline-flex items-center gap-1 text-xs font-semibold text-coral">View clip <ArrowUpRight className="size-4" /></Link>
          </div>
          <h2 className="mt-3 break-words text-xl font-semibold tracking-tight">{draft.title}</h2>
        </div>
        <div>
          <div className="mb-2 flex justify-between gap-2 text-sm">
            <label className="font-medium" htmlFor="draft-caption">Caption & hashtags</label>
            <span className={count > 2200 ? "text-red-700" : "text-slate-500"}>{count} / 2200</span>
          </div>
          <textarea id="draft-caption" className="field min-h-44 resize-y leading-6 read-only:bg-slate-50" value={caption}
            readOnly={!editable || action.isPending}
            onChange={event => setEdit({ revision: edit?.revision ?? draft.revision, caption: event.target.value })} />
          {editable && <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-slate-500">{stale ? "This draft changed in another tab." : dirty ? "Unsaved changes" : "Saved locally"}</span>
            <div className="flex items-center gap-1">
              {dirty && <Button size="sm" variant="ghost" disabled={action.isPending} onClick={() => setEdit(null)}>Reset</Button>}
              <Button size="sm" variant="secondary" disabled={!dirty || stale || count > 2200 || action.isPending}
                onClick={() => action.mutate("save")}><Save className="size-3.5" /> Save changes</Button>
            </div>
          </div>}
        </div>
        {draft.error_message && <InlineNotice tone="error" message={draft.error_message} />}
        {action.error && <InlineNotice tone="error" message={action.error.message} />}
        {publishing && <p role="status" className="flex items-center gap-2 text-sm"><LoaderCircle className="size-4 animate-spin" />
          {draft.status === "submitting" ? "Publishing" : draft.step ?? "Queued"} · @{draft.username}</p>}
        {draft.status === "published" && <InlineNotice tone="success"
          message={`Published to @${draft.username}${draft.media_id ? ` · Media ID ${draft.media_id}` : ""}`} />}
        {draft.status === "unknown" && <Button onClick={() => action.mutate("check")} disabled={action.isPending} variant="secondary">
          <RefreshCw className="size-4" /> Check status for @{draft.username}</Button>}
        {editable && <div className="space-y-4 border-t pt-4">
          {account?.username ? (
            <p className="text-sm text-slate-600">Publish as <strong>@{account.username}</strong>{dirty && " after saving changes"}</p>
          ) : (
            <p className="text-sm text-slate-600"><Link className="font-semibold text-coral" to="/settings">Connect Instagram in Settings</Link> when you’re ready to publish.</p>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ConfirmDialog key={`${draft.revision}-${account?.account_id}`}
              trigger={<Button disabled={!account?.account_id || action.isPending || !!draft.step || dirty || count > 2200}><Instagram className="size-4" /> Publish to Instagram</Button>}
              title={`Publish to @${account?.username}?`} variant="primary" confirmLabel="Publish now"
              description={`This will upload “${draft.title}” and its saved caption to Meta and publish a Reel on @${account?.username}. Anyone can see it.`}
              onConfirm={async () => { await action.mutateAsync("publish") }} />
            <ConfirmDialog key={draft.revision} trigger={<Button variant="ghost" disabled={action.isPending}><Trash2 className="size-4" /> Discard</Button>}
              title="Discard local draft?" description="This removes the draft and its edits. The original clip stays in your library."
              confirmLabel="Discard" onConfirm={async () => { await action.mutateAsync("discard") }} />
          </div>
        </div>}
      </div>
    </Card>
  )
}
