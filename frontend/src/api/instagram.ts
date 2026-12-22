import { useQuery } from "@tanstack/react-query"

import { api } from "./client"

export type InstagramAccount = {
  method?: "unified" | "page"
  account_id: string | null
  username: string | null
}

export type Draft = {
  clip_id: string
  revision: string
  title: string
  caption: string
  status: "draft" | "queued" | "submitting" | "unknown" | "published" | "failed"
  username: string | null
  media_id: string | null
  error_message: string | null
  step: string | null
}

export function instagram<T>(path: string, method: string, body?: object) {
  return api<T>(`/instagram${path}`, {
    method, headers: { "X-Media-Hub": "instagram" }, body: JSON.stringify(body),
  })
}

export function useInstagramAccount() {
  return useQuery({
    queryKey: ["instagram-account"],
    queryFn: () => api<InstagramAccount>("/instagram/account"),
  })
}

export function useDrafts(poll = true) {
  return useQuery({
    queryKey: ["drafts"],
    queryFn: () => api<Draft[]>("/instagram/drafts"),
    refetchInterval: ({ state }) => poll && state.data?.some(draft =>
      draft.step || ["queued", "submitting"].includes(draft.status)) ? 2500 : false,
  })
}
