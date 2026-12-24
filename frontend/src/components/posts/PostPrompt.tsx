import { useMutation } from "@tanstack/react-query"
import { Loader2, Sparkles, Undo2 } from "lucide-react"
import { useState } from "react"

import { api } from "../../api/client"
import { postHeaders, postPath, type Album, type Post } from "../../api/posts"
import { applyTextChanges, editInput, previousText, type EditScope, type EditSuggestions, type TextChange } from "../../lib/postEdits"
import { EditorialStyleSelect } from "../EditorialStyleSelect"
import { InlineNotice } from "../InlineNotice"
import { Button } from "../ui/Button"

type Props = {
  post: Post
  album: Album
  index: number
  onApply: (album: Album) => void
}

type Snapshot = { album: Album; revision: string }

function fieldLabel(change: TextChange) {
  if (change.field === "caption") return "Caption"
  return `Page ${change.page} · ${change.field === "headline" ? "Headline" : "Page text"}`
}

export function PostPrompt({ post, album, index, onApply }: Props) {
  const [prompt, setPrompt] = useState("")
  const [scope, setScope] = useState<EditScope | "append">("post")
  const [count, setCount] = useState(1)
  const remaining = 20 - album.pages.length
  const append = scope === "append"
  const amount = Math.min(remaining, count)
  const restyle = !append && !prompt.trim()
  const ready = append ? remaining > 0 : !restyle || (scope === "caption" ? !!album.caption.trim()
    : scope === "page" ? !!(album.pages[index].headline || album.pages[index].body).trim() : true)
  const [excluded, setExcluded] = useState<number[]>([])
  const [undo, setUndo] = useState<(Snapshot & { before: Album }) | null>(null)
  const matches = (base: Snapshot) =>
    base.revision === post.revision && JSON.stringify(base.album) === JSON.stringify(album)

  const suggest = useMutation({
    mutationFn: async (base: Snapshot) => {
      const input = append ? {
        ...editInput(base.album, index, "post", prompt.trim() || "Continue this post using its source material."),
        additional_pages: amount,
      } : editInput(base.album, index, scope, restyle
        ? "Rewrite the existing text in the selected editorial style. Keep the same facts, language and page count. Leave empty fields blank."
        : prompt)
      const result = await api<EditSuggestions>(`/posts${postPath(post, "/suggest-edits")}`, {
        method: "POST", headers: postHeaders, body: JSON.stringify(input),
      })
      return { base, changes: result.changes, additions: result.new_pages ?? [] }
    },
  })

  const review = suggest.data
  const stale = review && !matches(review.base)
  const applied = undo && matches(undo)
  const selected = review?.changes.filter((_, i) => !excluded.includes(i)) ?? []

  const additions = review?.additions.filter((_, i) => !excluded.includes(review.changes.length + i)) ?? []
  const selectedCount = selected.length + additions.length
  const buttonText = additions.length && !selected.length
    ? `Add ${additions.length} ${additions.length === 1 ? "page" : "pages"}`
    : `Apply ${selectedCount} ${selectedCount === 1 ? "change" : "changes"}`

  function toggle(i: number) {
    setExcluded(current => current.includes(i) ? current.filter(n => n !== i) : [...current, i])
  }

  function requestEdits() {
    if (!ready || suggest.isPending) return
    setExcluded([])
    suggest.mutate({ album, revision: post.revision })
  }

  function apply() {
    if (stale || !selectedCount) return
    const next = applyTextChanges(album, selected, additions)
    setUndo({ revision: post.revision, before: album, album: next })
    onApply(next)
    suggest.reset()
    setPrompt("")
    setScope("post")
  }

  return (
    <section className="space-y-3 rounded-xl border border-orange-200 bg-orange-50/50 p-3.5" aria-label="Prompt editor">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label htmlFor="edit-instruction" className="flex items-center gap-2 font-semibold">
          <Sparkles className="size-4 text-coral" /> Edit with a prompt
        </label>
        <select aria-label="Edit scope" disabled={suggest.isPending}
          className="field w-auto rounded-lg px-2 py-1.5 text-xs font-semibold" value={scope}
          onChange={event => { setScope(event.target.value as EditScope | "append"); suggest.reset() }}>
          <option value="post">Entire post</option>
          <option value="append" disabled={!remaining}>Add pages</option>
          <option value="page">{album.pages.length === 1 ? "Page text & headline" : `Page ${index + 1} only`}</option>
          <option value="caption">Caption only</option>
        </select>
      </div>
      <EditorialStyleSelect value={album.editorial_style} disabled={suggest.isPending} onChange={style => {
        suggest.reset()
        onApply({ ...album, editorial_style: style })
      }} />
      {append && <label className="flex flex-wrap items-center gap-2 text-xs font-medium">
        New pages
        <select className="field w-auto py-1.5" disabled={suggest.isPending} value={amount}
          onChange={event => { setCount(Number(event.target.value)); suggest.reset() }}>
          {Array.from({ length: remaining }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
        </select>
        <span className="text-slate-500">{album.pages.length + amount} pages in total</span>
      </label>}
      <textarea id="edit-instruction" className="field block resize-y leading-5" rows={2} maxLength={4000}
        placeholder={append ? "Optional focus or language for the new pages…" :
          scope === "caption" ? "Shorten the caption and end with a question…" :
          scope === "page" ? (index === 0 ? "Shorten this headline…" : "Shorten this paragraph…") : "Leave blank to preview this style, or describe a specific edit…"}
        value={prompt} disabled={suggest.isPending}
        onChange={event => { setPrompt(event.target.value); suggest.reset() }}
        onKeyDown={event => {
          if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
            event.preventDefault()
            requestEdits()
          }
        }} />
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="secondary" size="sm" disabled={suggest.isPending || !ready} onClick={requestEdits}>
          {suggest.isPending && <Loader2 className="size-3.5 animate-spin" />}
          {suggest.isPending ? "Revising…" : review ? "Try again" : append ? "Suggest pages" : restyle ? "Preview style" : "Suggest edits"}
        </Button>
        {review && <Button variant="ghost" size="sm" onClick={() => suggest.reset()}>Discard</Button>}
        {!review && !suggest.isPending && applied &&
          <Button variant="ghost" size="sm" onClick={() => { onApply(undo.before); setUndo(null) }}>
            <Undo2 className="size-3.5" /> Undo prompt edit
          </Button>}
        {!review && !suggest.isPending && <span role="status" className="text-xs text-slate-600">
          {applied ? "Applied to draft. Save changes to keep the edits." : "Review suggestions before applying."}
        </span>}
      </div>
      {suggest.error && <InlineNotice tone="error" message={suggest.error.message} />}
      {stale && <InlineNotice message="The draft changed. Try again to revise the latest text." />}
      {review && !stale && (review.changes.length + review.additions.length === 0 ?
        <InlineNotice message="No edits suggested. To extend this post, choose Add pages and set the number of new pages." /> :
        <>
          <div className="max-h-80 space-y-2 overflow-y-auto">
            {review.changes.map((change, i) => (
              <label key={i} className="flex cursor-pointer items-start gap-2.5 rounded-lg border bg-white p-3">
                <input type="checkbox" className="mt-0.5 accent-coral" checked={!excluded.includes(i)}
                  onChange={() => toggle(i)} />
                <span className="min-w-0 space-y-1 break-words">
                  <span className="block text-xs font-semibold">{fieldLabel(change)}</span>
                  <span className="block whitespace-pre-wrap text-xs leading-5 text-slate-500">
                    <span className="mr-1.5 font-semibold">Current</span>{previousText(review.base.album, change) || "(empty)"}
                  </span>
                  <span className="block whitespace-pre-wrap font-medium leading-5 text-emerald-800">
                    <span className="mr-1.5 text-xs font-semibold">Suggested</span>{change.value || "(remove text)"}
                  </span>
                </span>
              </label>
            ))}
            {review.additions.map((page, i) => {
              const key = review.changes.length + i
              return (
                <label key={`new-${i}`} className="flex cursor-pointer items-start gap-2.5 rounded-lg border bg-white p-3">
                  <input type="checkbox" className="mt-0.5 accent-coral" checked={!excluded.includes(key)}
                    onChange={() => toggle(key)} />
                  <span className="min-w-0 space-y-1 break-words">
                    <span className="block text-xs font-semibold text-coral">New page {album.pages.length + i + 1}</span>
                    <span className="block whitespace-pre-wrap leading-5 text-slate-600">{page.body}</span>
                  </span>
                </label>
              )
            })}
          </div>
          <Button size="sm" disabled={!selectedCount} onClick={apply}>{buttonText}</Button>
        </>
      )}
    </section>
  )
}
