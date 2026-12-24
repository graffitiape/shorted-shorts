import { useQuery } from "@tanstack/react-query"

import { api } from "../../api/client"
import type { Design, Post, PostSubtitles, SubtitleCue } from "../../api/posts"
import { excerptLength, videoRange } from "../../lib/videoTrim"
import { useSubtitleGrammar } from "../useSubtitleGrammar"

export function usePostSubtitles(postId: string, enabled = true) {
  return useQuery({
    queryKey: ["post-subtitles", postId],
    queryFn: ({ signal }) => api<SubtitleCue[]>(`/posts/${postId}/subtitles`, { signal }),
    enabled, staleTime: 60_000,
  })
}

export function usePostSubtitleDraft(post: Post, design: Design, onChange: (options: PostSubtitles) => void) {
  const cues = usePostSubtitles(post.id, !!post.video_panel && design.subtitles?.enabled !== false)
  const options: PostSubtitles = design.subtitles ?? { enabled: true, edits: {} }
  const { enabled, edits } = options
  const range = videoRange(design.trim, excerptLength(post.source))
  const lines = (cues.data ?? []).filter(cue => cue.start_ms < range.end_ms && cue.end_ms > range.start_ms)

  function change(changes: Record<string, string>) {
    const next = { ...edits, ...changes }
    for (const cue of lines) {
      if (next[cue.id] === cue.text) delete next[cue.id]
    }
    onChange({ ...options, edits: next })
  }

  const active = !!post.video_panel && enabled
  const grammar = useSubtitleGrammar(lines, edits, change, active, 80)
  const busy = active && (cues.isPending || grammar.busy)
  return { options, range, lines, change, cues, grammar, busy }
}
