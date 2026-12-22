import { FilePenLine, Instagram, Settings } from "lucide-react"
import { Link, Navigate, useParams } from "react-router-dom"

import { useDrafts, useInstagramAccount } from "../api/instagram"
import { EmptyState } from "../components/EmptyState"
import { InlineNotice } from "../components/InlineNotice"
import { DraftEditor } from "../components/instagram/DraftEditor"
import { PageHeader } from "../components/PageHeader"
import { Badge } from "../components/ui/Badge"
import { Card } from "../components/ui/Card"
import { cn } from "../lib/utils"

export function DraftsPage() {
  const { clipId } = useParams()
  const drafts = useDrafts()
  const account = useInstagramAccount()
  const items = drafts.data ?? []
  const selected = clipId ? items.find(item => item.clip_id === clipId) : items.find(item => item.status !== "published") ?? items[0]

  if (!clipId && selected) return <Navigate replace to={`/drafts/${selected.clip_id}`} />

  return (
    <div className="mx-auto max-w-[1450px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      <PageHeader eyebrow="Instagram Reels" title="Drafts"
        description="Drafts are saved on this computer. Only confirmed posts go to Instagram."
        action={<Link to="/settings" className="inline-flex items-center gap-2 self-start rounded-xl border bg-white px-4 py-2 text-sm font-semibold hover:bg-slate-50">
          {account.data?.username ? <><Instagram className="size-4" /> @{account.data.username}</> : <><Settings className="size-4" /> Connect Instagram</>}
        </Link>}
      />
      <div className="mt-8">
        {drafts.error && <InlineNotice tone="error" message={drafts.error.message} />}
        {drafts.isLoading && <p className="text-sm text-slate-500">Loading drafts…</p>}
        {drafts.isSuccess && !items.length && (
          <Card><EmptyState icon={FilePenLine} title="No Instagram drafts yet"
            description="Open a finished clip and choose Create Instagram draft to bring its video and caption here."
            action={<Link className="text-sm font-semibold text-coral" to="/clips">Browse clips →</Link>} /></Card>
        )}
        {items.length > 0 && (
          <div className="grid min-w-0 items-start gap-5 xl:grid-cols-[260px_minmax(0,1fr)]">
            <nav aria-label="Instagram posts" className="flex max-h-[72vh] gap-2 overflow-auto pb-1 xl:flex-col">
              {items.map(item => (
                <Link key={item.clip_id} to={`/drafts/${item.clip_id}`}
                  aria-current={selected === item ? "page" : undefined}
                  className={cn("w-52 shrink-0 rounded-2xl border bg-white p-4 transition hover:border-coral/60 xl:w-full", selected === item && "border-coral bg-orange-50")}>
                  <Badge>{item.status}</Badge>
                  <p className="mt-2 line-clamp-2 break-words text-sm font-semibold">{item.title}</p>
                </Link>
              ))}
            </nav>
            {selected ? <DraftEditor key={selected.clip_id} draft={selected} account={account.data} /> :
              <InlineNotice message="This draft is no longer available. Select another post." />}
          </div>
        )}
      </div>
    </div>
  )
}
