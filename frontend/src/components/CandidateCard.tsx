import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Clapperboard, Save, Scissors, Sparkles, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"

import { api } from "../api/client"
import { clipRangeError, secondsToMilliseconds, segmentsInRange } from "../lib/transcriptSelection"
import { formatTimestamp } from "../lib/utils"
import type { Candidate, TranscriptSegment } from "../types"
import { InlineNotice } from "./InlineNotice"
import { RenderClipDialog } from "./RenderClipDialog"
import { Badge } from "./ui/Badge"
import { Button } from "./ui/Button"
import { Card } from "./ui/Card"

export function CandidateCard({ candidate, segments }: { candidate: Candidate; segments: TranscriptSegment[] }) {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState(candidate.title)
  const [caption, setCaption] = useState(candidate.suggested_caption)
  const [start, setStart] = useState(String(candidate.start_ms / 1000))
  const [end, setEnd] = useState(String(candidate.end_ms / 1000))
  const [editorOpen, setEditorOpen] = useState(false)
  const [queued, setQueued] = useState(false)

  useEffect(() => {
    setTitle(candidate.title)
    setCaption(candidate.suggested_caption)
    setStart(String(candidate.start_ms / 1000))
    setEnd(String(candidate.end_ms / 1000))
  }, [candidate.id, candidate.title, candidate.suggested_caption, candidate.start_ms, candidate.end_ms])

  const range = { startMs: secondsToMilliseconds(start), endMs: secondsToMilliseconds(end) }
  const save = useMutation({
    mutationFn: () => api<Candidate>(`/candidates/${candidate.id}`, { method: "PATCH", body: JSON.stringify({ title: title.trim(), suggested_caption: caption, start_ms: range.startMs, end_ms: range.endMs }) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["candidates", candidate.video_id] }),
  })
  const remove = useMutation({ mutationFn: () => api(`/candidates/${candidate.id}`, { method: "DELETE" }), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["candidates", candidate.video_id] }) })
  const busy = save.isPending || remove.isPending
  const duration = range.startMs != null && range.endMs != null ? (range.endMs - range.startMs) / 1000 : null
  const rangeError = clipRangeError(range)
  const excerpt = segmentsInRange(segments, range).map((segment) => segment.text).join(" ")
  const error = save.error?.message ?? remove.error?.message
  function resetFeedback() { save.reset(); setQueued(false) }
  function openEditor() { resetFeedback(); setEditorOpen(true) }

  return (
    <Card className="h-fit p-5">
      <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><Badge>{candidate.source}</Badge>{candidate.source === "ai" && <span className="flex items-center gap-1 text-xs text-slate-500"><Sparkles className="size-3.5 text-violet-500" /> {Math.round(candidate.editorial_score * 100)} editorial score</span>}</div><button onClick={() => remove.mutate()} disabled={busy} className="text-slate-400 hover:text-red-600 disabled:opacity-50" aria-label="Delete candidate"><Trash2 className="size-4" /></button></div>
      <fieldset disabled={busy} className="min-w-0">
        <input aria-label="Candidate title" maxLength={300} value={title} onChange={(event) => { setTitle(event.target.value); resetFeedback() }} className="mt-4 w-full border-0 bg-transparent p-0 text-lg font-semibold outline-none" />
        <p className="mt-2 text-sm leading-6 text-slate-500">{candidate.summary || candidate.reason}</p>
        <div className="mt-4 rounded-xl border border-slate-100 bg-slate-50 p-3"><div className="flex flex-wrap items-center justify-between gap-2"><p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">Source speech</p><Button variant="secondary" size="sm" disabled={!segments.length} aria-haspopup="dialog" onClick={openEditor}><Scissors className="size-3.5" /> Trim by subtitles</Button></div><p className="mt-2 max-h-36 overflow-y-auto text-xs leading-5 text-slate-600">{excerpt || "No transcript text overlaps this range."}</p></div>
        <div className="mt-4 grid grid-cols-[1fr_1fr_auto] items-end gap-3"><label className="text-xs font-medium text-slate-500">Start (seconds)<input type="number" min="0" step="0.001" className="field mt-1" value={start} onChange={(event) => { setStart(event.target.value); resetFeedback() }} /></label><label className="text-xs font-medium text-slate-500">End (seconds)<input type="number" min="0" step="0.001" className="field mt-1" value={end} onChange={(event) => { setEnd(event.target.value); resetFeedback() }} /></label><div className="pb-3 text-xs font-semibold text-slate-500">{rangeError || duration == null ? "Invalid" : `${duration.toFixed(1)}s`}</div></div>
        <label className="mt-4 block text-xs font-medium text-slate-500">Caption<textarea value={caption} onChange={(event) => { setCaption(event.target.value); resetFeedback() }} rows={3} className="field mt-1 resize-none" /></label>
      </fieldset>
      {candidate.reason && <p className="mt-4 border-l-2 border-coral/40 pl-3 text-xs leading-5 text-slate-500"><strong className="text-ink">Why this works:</strong> {candidate.reason}</p>}
      {rangeError && <div className="mt-4"><InlineNotice tone="error" message={rangeError} /></div>}
      {error && <div className="mt-4"><InlineNotice tone="error" message={error} /></div>}
      {save.isSuccess && <div className="mt-4"><InlineNotice tone="success" message="Clip changes saved." /></div>}
      {queued && <div className="mt-4"><InlineNotice tone="success" message="Render queued with your edits. It will appear in Generated Clips when ready." /></div>}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3"><span className="text-xs text-slate-400">{range.startMs == null ? "Not set" : formatTimestamp(range.startMs)} → {range.endMs == null ? "Not set" : formatTimestamp(range.endMs)}</span><div className="flex gap-2"><Button variant="secondary" onClick={() => save.mutate()} disabled={!!rangeError || !title.trim() || busy}><Save className="size-4" /> Save</Button><Button onClick={openEditor} disabled={busy} aria-haspopup="dialog"><Clapperboard className="size-4" /> Render clip</Button></div></div>
      {editorOpen && <RenderClipDialog candidate={candidate} segments={segments} initial={{ title, caption, start, end }} onClose={() => setEditorOpen(false)} onRendered={() => { setEditorOpen(false); setQueued(true) }} />}
    </Card>
  )
}
