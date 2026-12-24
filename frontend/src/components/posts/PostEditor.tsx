import { Copy, ExternalLink, Save, Trash2, Upload } from "lucide-react"
import { useState } from "react"
import { useNavigate } from "react-router-dom"

import { postAction, postPath, type Design, type Post } from "../../api/posts"
import { cn, formatTimestamp } from "../../lib/utils"
import { InlineNotice } from "../InlineNotice"
import { Button } from "../ui/Button"
import { Card } from "../ui/Card"
import { ConfirmDialog } from "../ui/ConfirmDialog"
import { PageStrip } from "./PageStrip"
import { usePostAlbum } from "./usePostAlbum"
import { PostPrompt } from "./PostPrompt"
import { usePostSubtitleDraft } from "./usePostSubtitles"
import { PostSubtitleEditor } from "./PostSubtitleEditor"
import { PostPreview } from "./PostPreview"

export function PostEditor({ initial }: { initial: Post }) {
  const navigate = useNavigate()
  const { post, album, replaceAlbum, design, dirty, invalid, index, seconds, setSeconds, changePages, update, revert, invalidate, save } = usePostAlbum(initial)
  const [copyStatus, setCopyStatus] = useState("")
  const source = post.source
  const multiple = album.pages.length > 1
  const cover = index === 0
  const subtitles = usePostSubtitleDraft(post, design, options => update({ subtitles: options }))
  const savingBlocked = save.isPending || subtitles.busy

  async function copyCaption() {
    try {
      await navigator.clipboard.writeText(design.caption)
      setCopyStatus("Copied")
    } catch {
      setCopyStatus("Select and copy manually")
    }
  }

  return (
    <>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div><p className="eyebrow">Demokracia Sot! · {source.kind}</p><h1 className="page-title mt-2">Edit post</h1></div>
        <ConfirmDialog trigger={<Button variant="ghost" disabled={save.isPending}><Trash2 className="size-4" /> Delete post</Button>}
          title="Delete this post?" description="The local draft and all its saved pages will be removed. Your videos and clips will stay in the library."
          onConfirm={async () => {
            await postAction(postPath(post), {}, "DELETE")
            invalidate()
            navigate("/posts", { replace: true })
          }} />
      </div>
      <PageStrip pages={album.pages} index={index} onChange={changePages} disabled={save.isPending} />
      <div className="grid min-w-0 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(320px,0.9fr)]">
        <Card className="min-w-0 p-4 sm:p-6">
          <fieldset disabled={save.isPending} className="min-w-0 space-y-5 text-sm">
            {source.url && <a target="_blank" rel="noreferrer" href={source.url}
              className="flex items-center gap-2 rounded-xl bg-slate-100 px-3 py-2 text-xs text-slate-600">
              <ExternalLink className="size-4 shrink-0" />
              <span className="min-w-0 truncate">{source.title || source.url}</span>
              {source.end_ms && <span className="ml-auto shrink-0">{formatTimestamp(source.start_ms ?? 0)} – {formatTimestamp(source.end_ms)}</span>}
            </a>}
            <PostPrompt post={post} album={album} index={index} onApply={next => {
              replaceAlbum(next)
              setCopyStatus("")
            }} />
            {cover && post.video_panel && (
              <PostSubtitleEditor draft={subtitles} onChange={subtitles => update({ subtitles })} />
            )}
            {cover && <label className="block font-semibold">Headline
              <textarea className="field mt-2 min-h-24 text-base" rows={3} maxLength={150} value={design.headline}
                onChange={event => update({ headline: event.target.value })} />
              <span className="block text-xs font-normal text-slate-500">Use line breaks to control wrapping · {design.headline.length}/150</span>
            </label>}
            <label className="block font-semibold">Page text {cover && <span className="font-normal text-slate-500">(optional)</span>}
              <textarea className="field mt-2 font-normal leading-6" rows={cover ? 3 : 8} maxLength={420} value={design.body}
                placeholder={cover ? "Add supporting details to this page…" : "Write the text for this page…"} onChange={event => update({ body: event.target.value })} />
              <span className="block text-right text-xs font-normal text-slate-500">{design.body.length}/420</span>
            </label>
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label htmlFor="post-caption" className="font-semibold">{multiple ? "Shared caption" : "Caption"}</label>
                <Button size="sm" variant="ghost" disabled={!design.caption} onClick={copyCaption}>
                  <Copy className="size-3.5" /> {copyStatus || "Copy caption"}
                </Button>
              </div>
              <textarea id="post-caption" className="field leading-6" rows={5} maxLength={2200} value={design.caption}
                onChange={event => { setCopyStatus(""); update({ caption: event.target.value }) }} />
              <p className="text-right text-xs text-slate-500">{design.caption.length}/2200</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {cover && <label className="min-w-0 font-semibold">Source credit
                <input className="field mt-2 font-normal" maxLength={60} placeholder="Optional" value={design.credit}
                  onChange={event => update({ credit: event.target.value })} />
              </label>}
              {cover && <label className="min-w-0 font-semibold">Post date
                <input className="field mt-2 min-w-0 font-normal" type="date" value={design.stamp ?? ""}
                  onChange={event => update({ stamp: event.target.value || null })} />
              </label>}
              <label className="font-semibold">{multiple ? "All pages" : "Format"}
                <select className="field mt-2 font-normal" value={design.format}
                  onChange={event => update({ format: event.target.value as Design["format"] })}>
                  <option value="portrait">Portrait · 4:5</option>
                  <option value="square">Square · 1:1</option>
                  <option value="reel">Reel · 9:16</option>
                </select>
              </label>
              <div>
                <span className="font-semibold">{cover ? "Logo & theme" : "Background"}</span>
                <div className="mt-2 flex gap-2">
                  {(["dark", "light"] as const).map(theme => (
                    <button key={theme} aria-pressed={theme === design.theme} onClick={() => update({ theme })}
                      className={cn("h-10 flex-1 rounded-xl border font-medium capitalize", theme === "dark" ? "bg-[#1d1b1b] text-white" : "bg-white",
                        theme === design.theme && "ring-2 ring-coral ring-offset-2")}>{theme}</button>
                  ))}
                </div>
              </div>
            </div>
            {!design.image_key && source.end_ms && !multiple && <InlineNotice message="A frame could not be loaded. Try another frame or upload a cover." />}
            {cover && <div className="space-y-3 border-t pt-4">
              {source.end_ms && <div>
                <label htmlFor="cover-time" className="font-semibold">Cover frame · {seconds.toFixed(1)}s into original excerpt</label>
                <div className="mt-1 flex items-center gap-3">
                  <input id="cover-time" className="min-w-0 flex-1 accent-coral" type="range" min="0"
                    max={Math.max(0, (source.end_ms - (source.start_ms ?? 0)) / 1000 - 0.1)} step="0.1"
                    value={seconds} onChange={event => setSeconds(Number(event.target.value))} />
                  <Button size="sm" variant="secondary" disabled={savingBlocked} onClick={() => save.mutate(seconds)}>Use frame</Button>
                </div>
              </div>}
              <div className="flex flex-wrap items-center gap-4">
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border bg-white px-3 py-2 font-semibold focus-within:ring-2 focus-within:ring-coral">
                  <Upload className="size-4" /> {design.image_key ? "Replace image" : "Add image"}
                  <input className="sr-only" type="file" disabled={savingBlocked} accept="image/jpeg,image/png,image/webp"
                    onChange={event => {
                      const file = event.target.files?.[0]
                      if (file) save.mutate(file)
                      event.target.value = ""
                    }} />
                </label>
                {design.image_key && <label className="flex items-center gap-2">
                  <input type="checkbox" className="accent-coral" checked={design.show_image}
                    onChange={event => update({ show_image: event.target.checked })} /> Show image
                </label>}
              </div>
              {design.image_key && design.show_image && <label className="flex items-center gap-4 text-xs">
                Crop position <input className="min-w-0 flex-1 accent-coral" type="range" min="0" max="100"
                  value={design.focus} onChange={event => update({ focus: Number(event.target.value) })} />
              </label>}
              <p className="text-xs leading-5 text-slate-500">Choosing an image or frame saves the whole post. Check facts and image permissions before sharing.</p>
            </div>}
            {invalid >= 0 && <InlineNotice tone="error" message={invalid === 0
              ? "Enter a cover headline of up to 12 lines."
              : `Enter text on page ${invalid + 1}.`} />}
            {save.error && <InlineNotice tone="error" message={save.error.message} />}
            <div className="flex flex-wrap items-center gap-4">
              <Button disabled={!dirty || invalid >= 0 || savingBlocked} onClick={() => save.mutate(undefined)}>
                <Save className="size-4" /> Save changes
              </Button>
              {dirty && <Button variant="ghost" size="sm" onClick={revert}>Revert</Button>}
              <span className="text-xs text-slate-500" role="status">
                {save.isPending ? "Saving…" : subtitles.busy ? "Preparing subtitles…" : dirty ? "Unsaved changes" : "Saved locally"}
              </span>
            </div>
          </fieldset>
        </Card>
        <PostPreview checking={subtitles.busy} key={index} post={post} design={design} dirty={dirty} complete={invalid < 0} disabled={save.isPending}
          onSave={() => save.mutate(undefined)} onTrim={trim => update({ trim })} selectPage={selected => changePages(album.pages, selected)} />
      </div>
    </>
  )
}
