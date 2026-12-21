import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Scissors } from "lucide-react"
import { useState } from "react"

import { api } from "../api/client"
import { clipRangeError, secondsToMilliseconds, segmentsInRange, type ClipRange } from "../lib/transcriptSelection"
import type { Candidate, TranscriptSegment } from "../types"
import { InlineNotice } from "./InlineNotice"
import { TranscriptRangePicker } from "./TranscriptRangePicker"
import { Button } from "./ui/Button"
import { Card } from "./ui/Card"

export function TranscriptPanel({ videoId, segments }: { videoId: string; segments: TranscriptSegment[] }) {
  const queryClient = useQueryClient()
  const [start, setStart] = useState("")
  const [end, setEnd] = useState("")
  const [title, setTitle] = useState("Manual excerpt")
  const range = { startMs: secondsToMilliseconds(start), endMs: secondsToMilliseconds(end) }
  const selected = segmentsInRange(segments, range)
  const rangeError = clipRangeError(range)
  const duration = range.startMs != null && range.endMs != null ? (range.endMs - range.startMs) / 1000 : null
  const create = useMutation({
    mutationFn: () => api<Candidate>(`/videos/${videoId}/candidates`, { method: "POST", body: JSON.stringify({ start_ms: range.startMs, end_ms: range.endMs, title: title.trim(), summary: "", suggested_caption: "", reason: "Manually selected from the transcript.", source: "manual" }) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["candidates", videoId] })
      setStart("")
      setEnd("")
    },
  })
  function changeRange(next: ClipRange) {
    setStart(next.startMs == null ? "" : String(next.startMs / 1000))
    setEnd(next.endMs == null ? "" : String(next.endMs / 1000))
    create.reset()
  }
  return (
    <div className="grid gap-5 xl:grid-cols-[320px_1fr]">
      <Card className="h-fit p-4 xl:sticky xl:top-5">
        <p className="text-sm font-semibold">Clip by what is said</p>
        <p className="mt-1 text-xs leading-5 text-slate-500">Select subtitle lines to set your clip, then fine-tune the times if needed.</p>
        <label className="mt-4 block text-xs font-medium text-slate-500">Title<input className="field mt-1" maxLength={300} disabled={create.isPending} value={title} onChange={(event) => { setTitle(event.target.value); create.reset() }} /></label>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <label className="text-xs font-medium text-slate-500">Start (seconds)<input type="number" min="0" step="0.001" className="field mt-1" disabled={create.isPending} value={start} onChange={(event) => { setStart(event.target.value); create.reset() }} /></label>
          <label className="text-xs font-medium text-slate-500">End (seconds)<input type="number" min="0" step="0.001" className="field mt-1" disabled={create.isPending} value={end} onChange={(event) => { setEnd(event.target.value); create.reset() }} /></label>
        </div>
        {duration != null && duration > 0 && <p className="mt-3 text-xs font-semibold text-slate-500">{duration.toFixed(1)} seconds · {selected.length} subtitle lines</p>}
        {selected.length > 0 && <div className="mt-4 rounded-xl bg-slate-50 p-3"><p className="eyebrow">Selected speech</p><p className="mt-2 max-h-48 overflow-y-auto text-xs leading-5 text-slate-600">{selected.map((segment) => segment.text).join(" ")}</p></div>}
        {rangeError && <p className="mt-3 text-xs leading-5 text-slate-500">{rangeError}</p>}
        <Button className="mt-4 w-full" disabled={!!rangeError || !title.trim() || create.isPending} onClick={() => create.mutate()}><Scissors className="size-4" /> {create.isPending ? "Creating…" : "Create manual candidate"}</Button>
        {create.error && <div className="mt-3"><InlineNotice tone="error" message={create.error.message} /></div>}
        {create.isSuccess && <div className="mt-3"><InlineNotice tone="success" message="Candidate created. Open Suggested Clips to review and render it." /></div>}
      </Card>
      <Card className="overflow-hidden"><TranscriptRangePicker segments={segments} range={range} onChange={changeRange} disabled={create.isPending} /></Card>
    </div>
  )
}
