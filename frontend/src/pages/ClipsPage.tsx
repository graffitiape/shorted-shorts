import { useQuery } from "@tanstack/react-query"
import { Clapperboard } from "lucide-react"

import { api } from "../api/client"
import { ClipCard } from "../components/ClipCard"
import { EmptyState } from "../components/EmptyState"
import { PageHeader } from "../components/PageHeader"
import type { Clip } from "../types"

export function ClipsPage() {
  const clips = useQuery({ queryKey: ["clips"], queryFn: () => api<Clip[]>("/clips"), refetchInterval: 3000 })
  return <div className="mx-auto max-w-[1500px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10"><PageHeader eyebrow="Output library" title="Clips" description="Rendered vertical MP4s stay on this computer until you remove them." />{clips.data?.length ? <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5">{clips.data.map((clip) => <ClipCard key={clip.id} clip={clip} />)}</div> : <div className="mt-8 rounded-2xl border bg-paper"><EmptyState icon={Clapperboard} title="No clips yet" description="Choose a suggested or manual candidate from a video, review it, then render." /></div>}</div>
}

