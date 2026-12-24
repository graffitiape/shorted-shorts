import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { postAction, postPath, type Album, type Design, type Page, type Post } from "../../api/posts"

function recover(post: Post, key: string) {
  try {
    const draft = JSON.parse(sessionStorage.getItem(key) ?? "null")
    if (draft?.revision === post.revision) {
      if (draft.album?.pages?.length) return { ...post.album, ...draft.album } as Album
      if (draft.design) {
        const { caption, format, ...fields } = draft.design
        return { ...post.album, caption, format, pages: [{ ...post.album.pages[0], ...fields }] } as Album
      }
    }
  } catch { /* Storage is optional. */ }
  return post.album
}

export function usePostAlbum(initial: Post) {
  const cache = useQueryClient()
  const [post, setPost] = useState(initial)
  const recoveryKey = `post-edit-${post.id}`
  const [album, setAlbum] = useState<Album>(() => recover(post, recoveryKey))
  const [index, setIndex] = useState(0)
  const [seconds, setSeconds] = useState(album.pages[0].frame_seconds ?? 0)
  const page = album.pages[index]
  const dirty = JSON.stringify(album) !== JSON.stringify(post.album)
  const invalid = album.pages.findIndex((item, i) => i === 0
    ? !item.headline.trim() || item.headline.split("\n").length > 12
    : !item.body.trim())
  const design: Design = {
    ...page, subtitles: album.subtitles, trim: album.trim, caption: album.caption, format: album.format, page_number: index + 1, page_count: album.pages.length,
  }

  function update({ caption, format, trim, subtitles, ...values }: Partial<Page & Omit<Album, "pages">>) {
    setAlbum(current => ({
      ...current, subtitles: subtitles ?? current.subtitles, trim: trim === undefined ? current.trim : trim,
      caption: caption ?? current.caption, format: format ?? current.format,
      pages: current.pages.map((item, i) => i === index ? { ...item, ...values } : item),
    }))
  }
  function changePages(pages: Page[], selected: number) {
    setIndex(selected)
    setSeconds(pages[selected].frame_seconds ?? 0)
    setAlbum(current => ({ ...current, pages }))
  }
  function replaceAlbum(next: Album) {
    const selected = next.pages.length > album.pages.length ? album.pages.length : Math.min(index, next.pages.length - 1)
    setAlbum(next)
    setIndex(selected)
    if (selected !== index) setSeconds(next.pages[selected].frame_seconds ?? 0)
  }
  function revert() {
    setAlbum(post.album)
    setIndex(0)
    setSeconds(post.album.pages[0].frame_seconds ?? 0)
  }
  const invalidate = () => cache.invalidateQueries({ queryKey: ["posts"], exact: true })
  const save = useMutation({
    mutationFn: async (file?: File | number) => {
      if (typeof file === "number") {
        return postAction(postPath(post, "/frame") + `&seconds=${file}&page=${index}`, album)
      }
      if (!file) return postAction(postPath(post), album, "PUT")
      const data = new FormData()
      data.set("image", file)
      data.set("draft", JSON.stringify(album))
      return postAction(postPath(post, "/image") + `&page=${index}`, data)
    },
    onSuccess: next => {
      setPost(next)
      setAlbum(next.album)
      cache.setQueryData(["posts", post.id], next)
      invalidate()
    },
  })

  useEffect(() => {
    try {
      if (dirty) sessionStorage.setItem(recoveryKey, JSON.stringify({ revision: post.revision, album }))
      else sessionStorage.removeItem(recoveryKey)
    } catch { /* Explicit saves still use the local database. */ }
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true }
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty, recoveryKey, album, post.revision])

  return { post, album, replaceAlbum, design, dirty, invalid, index, seconds, setSeconds, changePages, update, revert, invalidate, save }
}
