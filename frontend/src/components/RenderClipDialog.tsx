import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Clapperboard, X } from "lucide-react"
import { useEffect, useId, useRef, useState } from "react"
import { createPortal } from "react-dom"

import { api } from "../api/client"
import { selectedSubtitleEdits, subtitleEditError, type SubtitleEdits } from "../lib/clipSubtitleEdits"
import { clipRangeError, secondsToMilliseconds, segmentsInRange, type ClipRange } from "../lib/transcriptSelection"
import type { Candidate, Clip, TranscriptSegment } from "../types"
import { ClipVideoPreview } from "./ClipVideoPreview"
import { InlineNotice } from "./InlineNotice"
import { useSubtitleGrammar } from "./useSubtitleGrammar"
import { SubtitleProofread } from "./SubtitleProofread"
import { TranscriptRangePicker } from "./TranscriptRangePicker"
import { Button } from "./ui/Button"

type Props = {
  candidate: Candidate
  segments: TranscriptSegment[]
  initial: { title: string; caption: string; start: string; end: string }
  onClose: () => void
  onRendered: () => void
}

export function RenderClipDialog({ candidate, segments, initial, onClose, onRendered }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const descriptionId = useId()
  const queryClient = useQueryClient()
  const [title, setTitle] = useState(initial.title)
  const [caption, setCaption] = useState(initial.caption)
  const [start, setStart] = useState(initial.start)
  const [end, setEnd] = useState(initial.end)
  const [textEdits, setTextEdits] = useState<SubtitleEdits>({})
  const [framing, setFraming] = useState<"fit_blur" | "center_crop">("fit_blur")
  const [subtitles, setSubtitles] = useState(true)
  const [logo, setLogo] = useState(true)
  const range = { startMs: secondsToMilliseconds(start), endMs: secondsToMilliseconds(end) }
  const selected = segmentsInRange(segments, range)
  const grammar = useSubtitleGrammar(selected, textEdits,
    changes => setTextEdits(current => ({ ...current, ...changes })), subtitles && !clipRangeError(range))
  const corrections = selectedSubtitleEdits(selected, textEdits)
  const previewError = clipRangeError(range) ?? (subtitles ? subtitleEditError(selected, textEdits) : null)
  const validationError = clipRangeError(range) ?? subtitleEditError(selected, textEdits) ?? (!title.trim() ? "Give this clip a title." : null)
  const cut = {
    start_ms: range.startMs,
    end_ms: range.endMs,
    framing_mode: framing,
    subtitle_enabled: subtitles,
    logo_enabled: logo,
    subtitle_edits: corrections,
  }
  const previewBody = JSON.stringify({
    ...cut,
    subtitle_edits: subtitles ? corrections : [],
  })
  const duration = range.startMs != null && range.endMs != null ? (range.endMs - range.startMs) / 1000 : null
  const render = useMutation({
    mutationFn: () => api<{ clip: Clip }>(`/candidates/${candidate.id}/render`, {
      method: "POST",
      body: JSON.stringify({ ...cut, title: title.trim(), caption }),
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clips"] })
      queryClient.invalidateQueries({ queryKey: ["candidates", candidate.video_id] })
      onRendered()
    },
  })

  useEffect(() => {
    const dialog = dialogRef.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  function changeRange(next: ClipRange) {
    setStart(next.startMs == null ? "" : String(next.startMs / 1000))
    setEnd(next.endMs == null ? "" : String(next.endMs / 1000))
    render.reset()
  }

  return createPortal(
    <dialog ref={dialogRef} aria-labelledby={titleId} aria-describedby={descriptionId} onCancel={(event) => { event.preventDefault(); if (!render.isPending) onClose() }} className="m-auto max-h-[92dvh] w-[calc(100%-1rem)] max-w-6xl overflow-hidden rounded-2xl border border-slate-200 bg-paper p-0 text-ink shadow-2xl backdrop:bg-ink/50 backdrop:backdrop-blur-sm sm:w-[calc(100%-3rem)]">
      <form onKeyDown={(event) => { if (event.key === "Enter" && event.target instanceof HTMLInputElement) event.preventDefault() }} onSubmit={(event) => { event.preventDefault(); if (!validationError && !render.isPending && !grammar.busy) render.mutate() }} className="flex max-h-[92dvh] flex-col">
        <header className="flex shrink-0 items-start justify-between gap-4 border-b px-5 py-4 sm:px-6">
          <div><h2 id={titleId} className="text-xl font-semibold">Review & render clip</h2><p id={descriptionId} className="mt-1 text-sm text-slate-500">Trim by subtitle or time. Grammar is checked automatically for the selected lines.</p></div>
          <Button type="button" variant="ghost" size="icon" aria-label="Close clip editor" disabled={render.isPending} onClick={onClose}><X className="size-5" /></Button>
        </header>
        <div className="min-h-0 overflow-y-auto p-4 sm:p-6">
          <fieldset disabled={render.isPending} className="grid min-w-0 auto-rows-min content-start items-start gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
            <div className="min-w-0 space-y-4 lg:col-start-1 lg:row-start-1">
              <div><h3 className="text-sm font-semibold">Clip timing</h3><p className="mt-1 text-xs leading-5 text-slate-500">One continuous excerpt. Fine-tune either boundary in seconds.</p></div>
              <div className="grid grid-cols-2 gap-3">
                <label className="text-xs font-medium text-slate-500">Start (seconds)<input type="number" min="0" step="0.001" className="field mt-1" value={start} onChange={(event) => { setStart(event.target.value); render.reset() }} /></label>
                <label className="text-xs font-medium text-slate-500">End (seconds)<input type="number" min="0" step="0.001" className="field mt-1" value={end} onChange={(event) => { setEnd(event.target.value); render.reset() }} /></label>
              </div>
              <p aria-live="polite" className="rounded-xl bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-600">{duration != null && duration > 0 ? `${duration.toFixed(1)} seconds` : "Choose a range"} · {selected.length} subtitle lines · {corrections.length} edited</p>
            </div>
            <div className="min-w-0 lg:col-start-2 lg:row-span-3 lg:row-start-1">
              <h3 className="text-sm font-semibold">Select & edit subtitles</h3>
              <p className="mb-3 mt-1 text-xs leading-5 text-slate-500">Edit the text in any included line. Corrections apply to this clip; the original transcript stays available.</p>
              <div className="mb-3">
                <SubtitleProofread automatic={grammar} disabled={!!previewError}
                  lines={selected.map(({ id, text }) => ({ id, text: textEdits[id] ?? text }))}
                  onApply={changes => { setTextEdits(current => ({ ...current, ...changes })); render.reset() }} />
              </div>
              <div className="overflow-hidden rounded-xl border"><TranscriptRangePicker compact checking={grammar.busy} segments={segments} range={range} onChange={changeRange} disabled={render.isPending} textEdits={textEdits} onTextChange={(id, text) => { setTextEdits((current) => ({ ...current, [id]: text })); render.reset() }} /></div>
              {!grammar.busy && selected.length > 0 && <div className="mt-4 rounded-xl bg-slate-50 p-3"><p className="eyebrow">Subtitle preview</p><p className="mt-2 max-h-28 overflow-y-auto text-sm leading-6 text-slate-600">{selected.map((segment) => textEdits[segment.id] ?? segment.text).join(" ")}</p></div>}
            </div>
            <div className="min-w-0 lg:col-start-1 lg:row-start-2">
              <ClipVideoPreview key={previewBody} candidateId={candidate.id} body={previewBody} disabled={render.isPending} ready={!previewError && !grammar.busy} />
            </div>
            <div className="min-w-0 space-y-4 lg:col-start-1 lg:row-start-3">
              <label className="block text-xs font-medium text-slate-500">Clip title<input className="field mt-1" maxLength={300} value={title} onChange={(event) => { setTitle(event.target.value); render.reset() }} /></label>
              <label className="block text-xs font-medium text-slate-500">Caption<textarea className="field mt-1 resize-y" rows={3} value={caption} onChange={(event) => { setCaption(event.target.value); render.reset() }} /></label>
              <label className="block text-xs font-medium text-slate-500">Framing<select className="field mt-1" value={framing} onChange={(event) => setFraming(event.target.value as typeof framing)}><option value="fit_blur">Fit + blurred background</option><option value="center_crop">Center crop</option></select></label>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={subtitles} onChange={(event) => setSubtitles(event.target.checked)} className="accent-coral" /> Burn subtitles</label>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={logo} onChange={(event) => setLogo(event.target.checked)} className="accent-coral" /> Add logo</label>
              {!subtitles && <p className="text-xs leading-5 text-slate-500">Turn on Burn subtitles to show your corrected text in the MP4.</p>}
            </div>
          </fieldset>
        </div>
        <footer className="shrink-0 space-y-3 border-t bg-white px-5 py-4 sm:px-6">
          {validationError && <p role="status" className="text-sm text-red-600">{validationError}</p>}
          {render.error && <InlineNotice tone="error" message={render.error.message} />}
          <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-xs text-slate-500">Your edits are applied when you start rendering.</p><div className="flex gap-2"><Button type="button" variant="secondary" disabled={render.isPending} onClick={onClose}>Cancel</Button><Button type="submit" disabled={!!validationError || render.isPending || grammar.busy}><Clapperboard className="size-4" /> {render.isPending ? "Queueing…" : "Start rendering"}</Button></div></div>
        </footer>
      </form>
    </dialog>,
    document.body,
  )
}
