import { ArrowLeft, ArrowRight, CopyPlus, Plus, Trash2 } from "lucide-react"
import { useEffect, useRef } from "react"

import type { Page } from "../../api/posts"
import { cn } from "../../lib/utils"
import { Button } from "../ui/Button"
import { ConfirmDialog } from "../ui/ConfirmDialog"

type Props = {
  pages: Page[]
  index: number
  disabled: boolean
  onChange: (pages: Page[], index: number) => void
}

export function PageStrip({ pages, index, onChange, disabled }: Props) {
  const selected = useRef<HTMLButtonElement>(null)
  const count = pages.length
  const current = pages[index]
  useEffect(() => {
    const button = selected.current
    const list = button?.parentElement
    if (!button || !list) return
    const delta = button.getBoundingClientRect().left - list.getBoundingClientRect().left
    if (delta < 0 || delta + button.offsetWidth > list.clientWidth) list.scrollLeft += delta
  }, [index, count])

  function insert(duplicate: boolean) {
    const next = [...pages]
    const page: Page = {
      theme: current.theme, headline: "", body: duplicate ? current.body : "", credit: "", stamp: null,
      image_key: null, frame_seconds: null, show_image: false, focus: 50,
    }
    next.splice(index + 1, 0, page)
    onChange(next, index + 1)
  }

  function move(to: number) {
    const next = [...pages]
    next.splice(index, 1)
    next.splice(to, 0, current)
    onChange(next, to)
  }

  return (
    <fieldset className="mb-5 min-w-0 space-y-3" disabled={disabled}>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-sm font-semibold">Page {index + 1} of {count}</h2>
        {count > 1 && <>
          <Button variant="secondary" size="sm" aria-label="Move page left" title="Move page left"
            disabled={!index} onClick={() => move(index - 1)}><ArrowLeft className="size-4" /></Button>
          <Button variant="secondary" size="sm" aria-label="Move page right" title="Move page right"
            disabled={index === count - 1} onClick={() => move(index + 1)}><ArrowRight className="size-4" /></Button>
          <ConfirmDialog title={`Remove page ${index + 1}?`} confirmLabel="Remove"
            description="This page will be excluded when you save the post. You can revert unsaved changes."
            trigger={<Button variant="secondary" size="sm" aria-label="Remove page" title="Remove page">
              <Trash2 className="size-4 text-red-600" /></Button>}
            onConfirm={() => onChange(pages.filter((_, i) => i !== index), Math.min(index, count - 2))} />
        </>}
        <Button variant="secondary" size="sm" disabled={count >= 20} onClick={() => insert(true)}>
          <CopyPlus className="size-4" />Duplicate
        </Button>
        <Button size="sm" disabled={count >= 20} onClick={() => insert(false)}>
          <Plus className="size-4" />Add page
        </Button>
      </div>
      {count > 1 && <div className="flex gap-2 overflow-x-auto pb-1" aria-label="Pages in reading order">
        {pages.map((page, i) => (
          <button key={i} ref={i === index ? selected : null} aria-pressed={i === index}
            aria-label={`Page ${i + 1}: ${i === 0 ? page.headline : page.body.slice(0, 60)}`} onClick={() => onChange(pages, i)}
            className={cn("flex w-44 shrink-0 items-center gap-3 rounded-xl border bg-white p-3 text-left text-xs font-semibold transition hover:border-coral",
              i === index && "border-coral bg-orange-50")}>
            <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg bg-slate-100", i === index && "bg-coral text-white")}>
              {i + 1}
            </span>
            <span className="line-clamp-2 break-words">{(i === 0 ? page.headline : page.body) || (i === 0 ? "Cover" : "Add text")}</span>
          </button>
        ))}
      </div>}
    </fieldset>
  )
}
