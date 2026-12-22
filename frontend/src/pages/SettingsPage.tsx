import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Archive, Database, FolderOpen, HardDrive, ShieldCheck, Trash2 } from "lucide-react"

import { api } from "../api/client"
import { InstagramSettings } from "../components/instagram/InstagramSettings"
import { InlineNotice } from "../components/InlineNotice"
import { PageHeader } from "../components/PageHeader"
import { AISettings } from "../components/AISettings"
import { Button } from "../components/ui/Button"
import { Card } from "../components/ui/Card"
import { formatBytes } from "../lib/utils"
import type { StorageStatus } from "../types"

export function SettingsPage() {
  const queryClient = useQueryClient()
  const storage = useQuery({ queryKey: ["storage"], queryFn: () => api<StorageStatus>("/system/storage") })
  const clear = useMutation({ mutationFn: () => api<{ message: string }>("/system/cache/clear", { method: "POST" }), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["storage"] }) })
  const open = useMutation({ mutationFn: () => api("/system/storage/open", { method: "POST" }) })
  const backup = useMutation({ mutationFn: () => api<{ path: string }>("/system/backup", { method: "POST" }) })
  return <div className="mx-auto max-w-5xl px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10"><PageHeader eyebrow="Local configuration" title="Settings" description="Connection health, storage, cache, and backups for this computer." /><div className="mt-8 grid gap-5"><AISettings /><InstagramSettings /><Card className="p-5 md:p-6"><div className="flex gap-3"><span className="grid size-11 place-items-center rounded-xl bg-sky-50 text-sky-600"><HardDrive className="size-5" /></span><div><p className="eyebrow">Storage</p><p className="mt-1 text-lg font-semibold">Local media</p></div></div><div className="mt-5 grid gap-3 sm:grid-cols-3"><div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-400">Generated clips</p><p className="mt-1 text-lg font-semibold">{formatBytes(storage.data?.generated_clips_bytes)}</p></div><div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-400">Source cache</p><p className="mt-1 text-lg font-semibold">{formatBytes(storage.data?.cache_bytes)}</p></div><div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-400">Temporary files</p><p className="mt-1 text-lg font-semibold">{formatBytes(storage.data?.temporary_bytes)}</p></div></div><div className="mt-4 space-y-2 text-xs text-slate-500"><p className="flex gap-2"><Database className="size-4 shrink-0" /><span className="break-all">{storage.data?.database_path}</span></p><p className="flex gap-2"><FolderOpen className="size-4 shrink-0" /><span className="break-all">{storage.data?.media_root}</span></p></div><div className="mt-5 flex flex-wrap gap-2"><Button variant="secondary" onClick={() => open.mutate()}><FolderOpen className="size-4" /> Open Media Folder</Button><Button variant="secondary" onClick={() => clear.mutate()}><Trash2 className="size-4" /> Clear Temporary Cache</Button><Button variant="secondary" onClick={() => backup.mutate()}><Archive className="size-4" /> Create Backup</Button></div>{clear.data && <div className="mt-4"><InlineNotice tone="success" message={clear.data.message} /></div>}{backup.data && <div className="mt-4"><InlineNotice tone="success" message={`Backup created: ${backup.data.path}`} /></div>}</Card><Card className="border-emerald-200 bg-emerald-50/50 p-5"><div className="flex gap-3"><ShieldCheck className="mt-0.5 size-5 shrink-0 text-emerald-600" /><div><p className="text-sm font-semibold text-emerald-900">Media Hub is running locally.</p><p className="mt-1 text-sm leading-6 text-emerald-800">Your database and generated media are stored on this computer. The default server accepts only localhost traffic and has no remote access or public-tunnel feature.</p></div></div></Card></div></div>
}

