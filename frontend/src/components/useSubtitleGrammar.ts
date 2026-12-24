import { useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { api } from "../api/client"
import { grammarEdits, uncheckedLines, type Correction, type GrammarLine, type SubtitleEdits } from "../lib/clipSubtitleEdits"

export async function proofread(lines: string[]) {
  const result = await api<{ changes: Correction[] }>("/subtitles/proofread", {
    method: "POST", headers: { "X-Media-Hub": "subtitles" },
    body: JSON.stringify({ lines }),
  })
  return result.changes
}

export function useSubtitleGrammar(
  lines: GrammarLine[], edits: SubtitleEdits, apply: (changes: SubtitleEdits) => void,
  enabled: boolean, limit = 4000,
) {
  const [checked, setChecked] = useState<SubtitleEdits>({})
  const [skipped, setSkipped] = useState(false)
  const pending = uncheckedLines(lines, edits, checked)
  const needed = enabled && !skipped && pending.size > 0
  // Key the request by the original text in order, never by what the user types.
  // A late response for a different cut stays in its own query.
  const input = lines.map(line => line.text)
  const key = needed ? JSON.stringify(input) : ""
  const [settled, setSettled] = useState("")
  useEffect(() => {
    if (!key) return
    const timer = window.setTimeout(() => setSettled(key), 450)
    return () => window.clearTimeout(timer)
  }, [key])
  const check = useQuery({
    queryKey: ["subtitle-grammar", input],
    queryFn: () => proofread(input),
    enabled: needed && key === settled,
    staleTime: Infinity, gcTime: 30 * 60_000, retry: false, refetchOnReconnect: false,
  })

  useEffect(() => {
    if (!needed || !check.data) return
    const changes = grammarEdits(lines, pending, check.data, limit)
    setChecked(current => ({ ...current, ...Object.fromEntries(lines.map(line => [line.id, line.text])) }))
    if (Object.keys(changes).length) apply(changes)
  }, [needed, check.data, pending, lines, limit, apply])

  return {
    busy: needed && !check.isError,
    failed: needed && check.isError,
    skipped,
    checked: lines.some(line => checked[line.id] === line.text),
    skip: () => setSkipped(true),
    retry: () => { void check.refetch() },
  }
}
