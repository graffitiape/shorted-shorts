import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, ArrowUpRight } from "lucide-react"
import { Link, useParams, useSearchParams } from "react-router-dom"

import { api } from "../api/client"
import { postImage, type Post } from "../api/posts"
import { InlineNotice } from "../components/InlineNotice"
import { PageHeader } from "../components/PageHeader"
import { PostComposer } from "../components/posts/PostComposer"
import { ShortPreview } from "../components/posts/ShortPreview"
import { PostEditor } from "../components/posts/PostEditor"
import { Card } from "../components/ui/Card"

export function PostsPage() {
  const { postId } = useParams()
  const [params] = useSearchParams()
  const library = useQuery({
    queryKey: ["posts"], queryFn: () => api<Post[]>("/posts"), enabled: !postId, refetchInterval: 5000,
  })
  const detail = useQuery({
    queryKey: ["posts", postId], queryFn: () => api<Post>(`/posts/${postId}`), enabled: !!postId,
  })

  return (
    <div className="mx-auto max-w-[1360px] px-5 pb-28 pt-8 md:px-10 md:pb-12 md:pt-10">
      {postId ? <>
        <Link to="/posts" className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-ink">
          <ArrowLeft className="size-4" /> All posts
        </Link>
        {detail.isLoading && <p>Opening post…</p>}
        {detail.error && <InlineNotice tone="error" message={detail.error.message} />}
        {detail.data && <PostEditor key={postId} initial={detail.data} />}
      </> : <>
        <PageHeader eyebrow="Demokracia Sot!" title="Posts"
          description="Finished shorts appear here automatically. Create or edit a post from a prompt, article or video." />
        <PostComposer key={params.toString()} video={params.get("video")} clip={params.get("clip")} />
        <div className="mb-4 mt-9 flex items-center gap-3">
          <h2 className="text-xl font-semibold tracking-tight">Saved posts</h2>
          <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs">{library.data?.length ?? 0}</span>
        </div>
        {library.error && <InlineNotice tone="error" message={library.error.message} />}
        {library.isLoading && <p>Loading posts…</p>}
        {library.data?.length === 0 && <p className="text-sm text-slate-500">Your first draft will appear here.</p>}
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
          {library.data?.map(post => (
            <Card key={post.id} className="relative h-full overflow-hidden hover:border-coral/60">
              {post.video_panel ? <ShortPreview key={post.revision} post={post} compact /> :
                <img loading="lazy" alt="" src={postImage(post, true)} className="aspect-[4/5] w-full bg-slate-100 object-contain" />}
              <Link to={`/posts/${post.id}`} className="block p-4 after:absolute after:inset-0 after:z-10">
                <div className="eyebrow flex items-center justify-between">
                  {post.source.kind === "clip" ? "Short" : post.source.kind}{post.album.pages.length > 1 && ` · ${post.album.pages.length} pages`}
                  <ArrowUpRight className="size-4" />
                </div>
                <p className="mt-2 line-clamp-2 break-words text-sm font-semibold">{post.design.headline}</p>
              </Link>
            </Card>
          ))}
        </div>
      </>}
    </div>
  )
}
