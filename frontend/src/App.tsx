import { Route, Routes } from "react-router-dom"

import { AppShell } from "./components/AppShell"
import { AddVideoPage } from "./pages/AddVideoPage"
import { BrandPage } from "./pages/BrandPage"
import { ClipDetailPage } from "./pages/ClipDetailPage"
import { ClipsPage } from "./pages/ClipsPage"
import { DashboardPage } from "./pages/DashboardPage"
import { DraftsPage } from "./pages/DraftsPage"
import { PostsPage } from "./pages/PostsPage"
import { SettingsPage } from "./pages/SettingsPage"
import { VideoDetailPage } from "./pages/VideoDetailPage"
import { VideosPage } from "./pages/VideosPage"

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<DashboardPage />} />
        <Route path="videos" element={<VideosPage />} />
        <Route path="videos/new" element={<AddVideoPage />} />
        <Route path="videos/:videoId" element={<VideoDetailPage />} />
        <Route path="clips" element={<ClipsPage />} />
        <Route path="clips/:clipId" element={<ClipDetailPage />} />
        <Route path="posts/:postId?" element={<PostsPage />} />
        <Route path="drafts/:clipId?" element={<DraftsPage />} />
        <Route path="brand" element={<BrandPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  )
}
