import { LoaderCircle, Play } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { apiVideo } from "../api/client"
import { InlineNotice } from "./InlineNotice"
import { Button } from "./ui/Button"

type Props = {
  candidateId: string
  body: string
  disabled: boolean
  ready: boolean
}

export function ClipVideoPreview({ candidateId, body, disabled, ready }: Props) {
  const [videoUrl, setVideoUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const activeRequest = useRef<AbortController | null>(null)
  const objectUrl = useRef<string | null>(null)

  useEffect(() => () => {
    activeRequest.current?.abort()
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current)
  }, [])

  async function loadPreview() {
    if (activeRequest.current) return
    const controller = new AbortController()
    activeRequest.current = controller
    setError(null)
    setLoading(true)
    try {
      const video = await apiVideo(`/candidates/${candidateId}/preview`, {
        method: "POST",
        body,
        signal: controller.signal,
      })
      if (controller.signal.aborted) return
      objectUrl.current = URL.createObjectURL(video)
      setVideoUrl(objectUrl.current)
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "The video preview could not be prepared.")
      }
    } finally {
      if (!controller.signal.aborted) {
        activeRequest.current = null
        setLoading(false)
      }
    }
  }

  function handlePlaybackError() {
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current)
    objectUrl.current = null
    setVideoUrl(null)
    setError("This browser could not play the preview. Try preparing it again.")
  }

  return (
    <section aria-label="Video preview" className="rounded-xl border bg-slate-50 p-3">
      <h3 className="text-sm font-semibold">Video preview</h3>
      {videoUrl ? (
        <video
          aria-label="Preview of the selected cut"
          className="mx-auto mt-3 max-h-[55dvh] w-full rounded-lg bg-black"
          controls
          playsInline
          preload="metadata"
          src={videoUrl}
          onError={handlePlaybackError}
        />
      ) : (
        <>
          <Button type="button" variant="secondary" size="sm" className="mt-2" disabled={disabled || !ready || loading} onClick={loadPreview}>
            {loading ? <LoaderCircle aria-hidden="true" className="size-3.5 animate-spin" /> : <Play aria-hidden="true" className="size-3.5" />}
            {loading ? "Preparing preview…" : error ? "Retry preview" : "Preview cut"}
          </Button>
          {loading && <p role="status" className="mt-2 text-xs leading-5 text-slate-500">The first preview may take longer while the source video downloads.</p>}
        </>
      )}
      {error && <div className="mt-2"><InlineNotice tone="error" message={error} /></div>}
    </section>
  )
}
