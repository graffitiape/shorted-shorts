import type { Album } from "../api/posts"

export type EditScope = "post" | "page" | "caption"
export type PageAddition = { body: string }
export type EditSuggestions = { changes: TextChange[]; new_pages?: PageAddition[] }

export type TextChange = {
  page: number
  field: "headline" | "body" | "caption"
  value: string
}

export function editInput(album: Album, index: number, scope: EditScope, prompt: string) {
  return {
    editorial_style: album.editorial_style, prompt: prompt.trim(), scope, page: index + 1, caption: album.caption,
    pages: album.pages.map(({ headline, body }, i) => ({ headline: i === 0 ? headline : "", body })),
  }
}

export function previousText(album: Album, change: TextChange) {
  return change.field === "caption" ? album.caption : album.pages[change.page - 1][change.field]
}

export function applyTextChanges(album: Album, changes: TextChange[], additions: PageAddition[] = []): Album {
  const next = { ...album, pages: album.pages.map(page => ({ ...page })) }
  for (const { field, page, value } of changes) {
    if (field === "caption") next.caption = value
    else next.pages[page - 1][field] = value
  }
  for (const { body } of additions) {
    next.pages.push({
      theme: album.pages[0].theme, headline: "", body, credit: "", stamp: null,
      image_key: null, frame_seconds: null, show_image: false, focus: 50,
    })
  }
  return next
}
