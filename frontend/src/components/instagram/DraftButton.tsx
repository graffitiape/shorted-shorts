import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Instagram } from "lucide-react"
import { useNavigate } from "react-router-dom"

import { instagram, useDrafts, type Draft } from "../../api/instagram"
import { InlineNotice } from "../InlineNotice"
import { Button } from "../ui/Button"

export function DraftButton({ clipId, compact }: { clipId: string; compact?: boolean }) {
  const navigate = useNavigate()
  const client = useQueryClient()
  const drafts = useDrafts(false)
  const existing = drafts.data?.find(item => item.clip_id === clipId)
  const create = useMutation({
    mutationFn: () => instagram<Draft>(`/drafts/${clipId}`, "POST"),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["drafts"] })
      navigate(`/drafts/${clipId}`)
    },
  })

  return (
    <>
      <Button variant={compact ? "secondary" : "primary"} className={compact ? "h-auto min-h-10 px-2 text-xs" : undefined} disabled={create.isPending} onClick={() => existing ? navigate(`/drafts/${clipId}`) : create.mutate()}>
        <Instagram className="size-4" />
        {existing?.status === "published" ? "View Instagram post details" : existing ? "Open Instagram draft" : create.isPending ? "Saving…" : "Create Instagram draft"}
      </Button>
      {create.error && <InlineNotice tone="error" message={create.error.message} />}
    </>
  )
}
