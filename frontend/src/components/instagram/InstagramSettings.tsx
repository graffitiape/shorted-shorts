import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Instagram, Unplug } from "lucide-react"
import { useState } from "react"

import { instagram, useInstagramAccount, type InstagramAccount } from "../../api/instagram"
import { InlineNotice } from "../InlineNotice"
import { Badge } from "../ui/Badge"
import { Button } from "../ui/Button"
import { Card } from "../ui/Card"
import { ConfirmDialog } from "../ui/ConfirmDialog"
import { InstagramSetupGuide } from "./InstagramSetupGuide"

export function InstagramSettings() {
  const client = useQueryClient()
  const account = useInstagramAccount()
  const [token, setToken] = useState("")
  const username = account.data?.username
  const [choice, setChoice] = useState<InstagramAccount["method"]>()
  const [handle, setHandle] = useState<string>()
  const method = choice ?? account.data?.method ?? "unified"
  const unified = method === "unified"
  const target = handle ?? (account.data?.method === "unified" ? username : "") ?? ""

  const connect = useMutation({
    mutationFn: () => instagram<InstagramAccount>("/account", "POST", {
      method, username: unified ? target.trim() : "", token: token.trim(),
    }),
    onSuccess: data => {
      setToken("")
      setHandle(undefined)
      setChoice(undefined)
      client.setQueryData(["instagram-account"], data)
    },
  })
  const disconnect = useMutation({
    mutationFn: () => instagram<void>("/account", "DELETE"),
    onSuccess: () => {
      setToken("")
      setHandle(undefined)
      setChoice(undefined)
      connect.reset()
      client.setQueryData(["instagram-account"], { account_id: null, username: null })
    },
  })

  const canConnect = Boolean(token.trim() && (!unified || target.trim())) && !connect.isPending && !disconnect.isPending

  return (
    <Card id="instagram" className="space-y-4 p-5 md:p-6">
      <div className="flex flex-wrap items-center gap-3">
        <span className="grid size-11 place-items-center rounded-xl bg-pink-50 text-pink-600"><Instagram className="size-5" /></span>
        <div className="flex-1">
          <p className="eyebrow">Instagram Reels</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold">{username ? `@${username}` : "Connect Instagram"}</h2>
            {username && <Badge>connected</Badge>}
          </div>
        </div>
        {username && <ConfirmDialog
          trigger={<Button variant="secondary" disabled={connect.isPending}><Unplug className="size-4" /> Disconnect</Button>}
          title={`Disconnect @${username}?`}
          description="Remove the saved access token from this computer. Local drafts and published Reels will stay where they are."
          confirmLabel="Disconnect" onConfirm={() => disconnect.mutateAsync()}
        />}
      </div>
      <p className="text-sm leading-6 text-slate-600">
        You can save drafts offline. Connect a Business or Creator account to publish after review.
      </p>
      <label className="block text-sm font-medium">
        Connection method
        <select className="field mt-2" value={method} disabled={connect.isPending || disconnect.isPending}
          onChange={event => {
            setChoice(event.target.value === "page" ? "page" : "unified")
            setToken("")
            connect.reset()
          }}>
          <option value="unified">Unified Login · No Facebook Page</option>
          <option value="page">Facebook Page</option>
        </select>
      </label>
      <InstagramSetupGuide unified={unified} />
      <form onSubmit={event => { event.preventDefault(); if (canConnect) connect.mutate() }}>
        {unified && (
          <label className="mb-4 block text-sm font-medium">
            Instagram username
            <input type="text" className="field mt-2" placeholder="@yourname" autoCapitalize="none" spellCheck={false}
              value={target} onChange={event => setHandle(event.target.value)} disabled={connect.isPending} required />
          </label>
        )}
        <label className="text-sm font-medium" htmlFor="meta-token">
          {unified ? "Unified Login system-user token" : "Facebook Page access token"}
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input id="meta-token" type="password" autoComplete="off" className="field min-w-0 flex-1" value={token}
            placeholder="Paste a token from Meta" onChange={event => setToken(event.target.value)} disabled={connect.isPending} />
          <Button type="submit" disabled={!canConnect}>{connect.isPending ? "Verifying…" : "Verify & connect"}</Button>
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">Media Hub checks the token with Meta and saves it in a private, unencrypted file on this computer, outside Media Hub backups. Keep this token secret.</p>
      </form>
      {(connect.error || account.error) && <InlineNotice tone="error" message={(connect.error ?? account.error)!.message} />}
    </Card>
  )
}
