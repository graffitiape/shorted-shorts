import { useMutation } from "@tanstack/react-query"
import { SpellCheck } from "lucide-react"
import { useState } from "react"

import { proofread, type useSubtitleGrammar } from "./useSubtitleGrammar"
import type { SubtitleEdits } from "../lib/clipSubtitleEdits"
import { Button } from "./ui/Button"
import { InlineNotice } from "./InlineNotice"

type Props = {
  lines: { id: string; text: string }[]
  onApply: (changes: SubtitleEdits) => void
  disabled?: boolean
  limit?: number
  automatic: ReturnType<typeof useSubtitleGrammar>
}

export function SubtitleProofread({ lines, onApply, disabled, automatic, limit = 4000 }: Props) {
  const [excluded, setExcluded] = useState<number[]>([])
  const check = useMutation({
    mutationFn: async (input: Props["lines"]) => {
      const result = await proofread(input.map(line => line.text))
      if (result.some(change => change.text.length > limit)) {
        throw new Error("A suggested line is too long. Try again or edit it manually.")
      }
      return result
    },
  })
  if (automatic.busy || automatic.failed) {
    return <div className="flex flex-wrap items-center gap-2 text-xs" role="status">
      <SpellCheck className="size-4" />
      {automatic.failed ? <>
        <span className="text-red-700">Grammar check failed. You can edit the original subtitles.</span>
        <Button type="button" size="sm" variant="secondary" onClick={automatic.retry}>Retry</Button>
      </> : <>
        <span>Correcting subtitle grammar and punctuation…</span>
        <Button type="button" size="sm" variant="ghost" onClick={automatic.skip}>Skip</Button>
      </>}
    </div>
  }
  // Never apply a late answer to a different selection or newer manual edit.
  const current = check.variables?.length === lines.length && lines.every((line, i) =>
    line.id === check.variables?.[i].id && line.text === check.variables[i].text)
  const changes = current ? check.data : undefined
  const selected = changes?.filter(change => !excluded.includes(change.index)) ?? []

  return (
    <div className="space-y-2">
      <Button type="button" size="sm" variant="secondary"
        disabled={disabled || check.isPending || !lines.length || lines.some(line => !line.text.trim())}
        onClick={() => { setExcluded([]); check.mutate(lines) }}>
        <SpellCheck className="size-4" /> {check.isPending ? "Checking subtitles…" : "Check grammar"}
      </Button>
      {automatic.checked && !automatic.skipped && !disabled && <span role="status" className="ml-2 text-xs text-slate-600">
        Grammar checked automatically
      </span>}
      {current && check.error && <InlineNotice tone="error" message={check.error.message} />}
      {changes && (changes.length === 0 ? <p className="text-xs text-slate-600">No corrections suggested.</p> :
        <div className="space-y-2 rounded-xl border bg-white p-3">
          <p className="text-xs font-semibold">Review subtitle changes</p>
          <div className="max-h-48 divide-y overflow-y-auto text-sm">
            {changes.map(({ index, text }) => <label key={index} className="flex cursor-pointer items-start gap-2 py-2">
              <input type="checkbox" className="mt-1 shrink-0 accent-coral" checked={!excluded.includes(index)}
                onChange={event => setExcluded(event.target.checked ? excluded.filter(i => i !== index) : [...excluded, index])} />
              <span className="grid min-w-0 flex-1 gap-2 break-words sm:grid-cols-2">
                <del className="text-slate-500">{lines[index].text}</del>
                <ins className="text-emerald-800 no-underline">{text}</ins>
              </span>
            </label>)}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" disabled={disabled || !selected.length} onClick={() => {
              onApply(Object.fromEntries(selected.map(({ index, text }) => [lines[index].id, text])))
              check.reset()
            }}>Apply corrections ({selected.length})</Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => check.reset()}>Discard</Button>
          </div>
        </div>)}
    </div>
  )
}
