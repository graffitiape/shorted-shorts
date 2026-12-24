import type { EditorialStyle } from "../lib/editorialStyle"
import { api } from "./client"

export type Page = {
  body: string
  image_key: string | null
  frame_seconds: number | null
  headline: string
  theme: "light" | "dark"
  credit: string
  stamp: string | null
  focus: number
  show_image: boolean
}

export type VideoTrim = { start_ms: number; end_ms: number }

export type SubtitleCue = { clip_edited?: boolean; id: string; text: string; start_ms: number; end_ms: number }
export type PostSubtitles = {
  enabled: boolean
  edits: Record<string, string>
  position?: number
  background_opacity?: number
}

export type Album = {
  subtitles?: PostSubtitles
  editorial_style: EditorialStyle
  trim: VideoTrim | null
  caption: string
  format: "square" | "portrait" | "reel"
  pages: Page[]
}

export type Design = Page & Omit<Album, "pages" | "editorial_style"> & { page_number: number; page_count: number }

export type Post = {
  album: Album
  id: string
  revision: string
  design: Design
  video_panel?: { top: number; bottom: number; height: number }
  source: {
    clip_id?: string | null
    trim_padding?: boolean
    kind: "prompt" | "article" | "video" | "clip"
    title: string
    url: string
    start_ms?: number
    end_ms?: number
    has_image: boolean
    frame_seconds?: number | null
  }
}

export const postHeaders = { "X-Media-Hub": "posts" }

export function postAction(path: string, body: object, method = "POST") {
  return api<Post>(`/posts${path}`, {
    method, headers: postHeaders, body: body instanceof FormData ? body : JSON.stringify(body),
  })
}

export function postPath(post: Post, suffix = "") {
  return `/${post.id}${suffix}?revision=${post.revision}`
}

// Playback settings do not change the still cover or transparent branding.
export function artworkKey(design: Design) {
  return JSON.stringify({ ...design, caption: "", trim: null, subtitles: undefined })
}

export function postImage(post: Post, thumbnail = false, index = 0) {
  return `/api/v1/posts${postPath(post, "/image")}&thumbnail=${thumbnail}&page=${index}`
}
