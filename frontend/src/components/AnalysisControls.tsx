import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ChevronDown, RefreshCw } from "lucide-react"
import { useState } from "react"

import { api } from "../api/client"
import type { Video } from "../types"
import { ClipPrompt } from "./ClipPrompt"
import { EditorialStyleSelect } from "./EditorialStyleSelect"
import { InlineNotice } from "./InlineNotice"
import { Button } from "./ui/Button"

export function AnalysisControls({ video, busy }: { video: Video, busy: boolean }) {
  const [style, setStyle] = useState(video.editorial_style)
  const [clipPrompt, setClipPrompt] = useState(video.clip_prompt)
  const [showPrompt, setShowPrompt] = useState(Boolean(video.clip_prompt))
  const [focus, setFocus] = useState(video.clickbait_focus)
  const queryClient = useQueryClient()
  const analyze = useMutation({
    mutationFn: () => api(`/videos/${video.id}/analyze?clickbait_focus=${focus}&editorial_style=${style}`, {
      method: "POST",
      body: JSON.stringify({ clip_prompt: clipPrompt.trim() }),
    }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["video", video.id] })
      await queryClient.invalidateQueries({ queryKey: ["candidates", video.id] })
    },
  })
  const disabled = busy || analyze.isPending

  return (
    <div className="flex min-w-0 max-w-full flex-col gap-2">
      <div className="flex flex-wrap items-center gap-3 sm:justify-end">
        <Button variant="ghost" size="sm" aria-expanded={showPrompt} onClick={() => setShowPrompt(!showPrompt)}>
          Clip prompt<ChevronDown className={showPrompt ? "size-4 rotate-180" : "size-4"} />
        </Button>
        <EditorialStyleSelect value={style} onChange={setStyle} disabled={disabled} compact />
        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium">
          <input type="checkbox" checked={focus} disabled={disabled} onChange={(event) => setFocus(event.target.checked)} className="size-4 accent-coral" />
          Clickbait focus
        </label>
        <Button variant="secondary" size="sm" onClick={() => analyze.mutate()} disabled={disabled}>
          <RefreshCw className="size-3.5" /> Analyze again
        </Button>
      </div>
      {showPrompt && (
        <div className="w-full max-w-2xl self-end rounded-xl border bg-paper p-4">
          <ClipPrompt value={clipPrompt} onChange={setClipPrompt} disabled={disabled} />
        </div>
      )}
      {(clipPrompt.trim() !== video.clip_prompt || focus !== video.clickbait_focus || style !== video.editorial_style) && (
        <p className="text-xs text-slate-600">Analyzing again replaces AI suggestions. Manual picks and rendered clips stay.</p>
      )}
      {analyze.error && <InlineNotice tone="error" message={analyze.error.message} />}
    </div>
  )
}
