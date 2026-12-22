import * as AlertDialog from "@radix-ui/react-alert-dialog"
import { useState } from "react"

import { Button } from "./Button"

export function ConfirmDialog({ trigger, title, description, confirmLabel = "Delete", variant = "danger", onConfirm }: { trigger: React.ReactNode; title: string; description: string; confirmLabel?: string; variant?: "primary" | "danger"; onConfirm: () => void | Promise<void> }) {
  const [open, setOpen] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function confirm() {
    setPending(true)
    setError(null)
    try {
      await onConfirm()
      setOpen(false)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The action could not be completed.")
    } finally {
      setPending(false)
    }
  }

  return (
    <AlertDialog.Root open={open} onOpenChange={(nextOpen) => { if (!pending) { setOpen(nextOpen); if (!nextOpen) setError(null) } }}>
      <AlertDialog.Trigger asChild>{trigger}</AlertDialog.Trigger>
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 z-50 bg-ink/40 backdrop-blur-sm" />
        <AlertDialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl bg-white p-6 shadow-soft">
          <AlertDialog.Title className="text-lg font-semibold">{title}</AlertDialog.Title>
          <AlertDialog.Description className="mt-2 text-sm leading-6 text-slate-500">{description}</AlertDialog.Description>
          {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="mt-6 flex justify-end gap-2">
            <AlertDialog.Cancel asChild><Button variant="secondary" disabled={pending}>Cancel</Button></AlertDialog.Cancel>
            <Button variant={variant} onClick={confirm} disabled={pending}>{pending ? "Working…" : confirmLabel}</Button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  )
}
