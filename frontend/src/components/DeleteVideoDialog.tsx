import { useMutation, useQueryClient } from "@tanstack/react-query"

import { api } from "../api/client"
import type { Video } from "../types"
import { ConfirmDialog } from "./ui/ConfirmDialog"

type Props = {
  video: Video
  trigger: React.ReactNode
  onDeleted?: () => void
}

export function DeleteVideoDialog({ video, trigger, onDeleted }: Props) {
  const queryClient = useQueryClient()
  const remove = useMutation({
    mutationFn: () => api<void>(`/videos/${video.id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.setQueryData<Video[]>(["videos"], (videos) => videos?.filter((item) => item.id !== video.id))
      queryClient.removeQueries({ queryKey: ["video", video.id] })
      queryClient.removeQueries({ queryKey: ["transcript", video.id] })
      queryClient.removeQueries({ queryKey: ["candidates", video.id] })
      queryClient.invalidateQueries({ queryKey: ["clips"] })
      queryClient.invalidateQueries({ queryKey: ["system"] })
      queryClient.invalidateQueries({ queryKey: ["storage"] })
      onDeleted?.()
    },
  })

  return (
    <ConfirmDialog
      trigger={trigger}
      title="Delete this video?"
      description={`“${video.title ?? "This video"}” and its transcript, clip suggestions, generated clips, and local media files will be permanently removed.`}
      confirmLabel="Delete video"
      onConfirm={() => remove.mutateAsync()}
    />
  )
}
