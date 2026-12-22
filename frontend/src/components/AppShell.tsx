import {
  Clapperboard,
  FileVideo,
  LayoutDashboard,
  Newspaper,
  Plus,
  Settings,
  ShieldCheck,
  Video,
} from "lucide-react"
import { NavLink, Outlet } from "react-router-dom"

import { cn } from "../lib/utils"

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/videos", label: "Videos", icon: Video },
  { to: "/clips", label: "Clips", icon: Clapperboard },
  { to: "/posts", label: "Posts", icon: Newspaper },
  { to: "/settings", label: "Settings", icon: Settings },
]

export function AppShell() {
  return (
    <div className="min-h-screen md:grid md:grid-cols-[238px_1fr]">
      <aside className="flex min-h-20 items-center justify-between bg-ink px-5 text-white md:sticky md:top-0 md:h-screen md:flex-col md:items-stretch md:px-4 md:py-6">
        <div>
          <NavLink to="/" className="flex items-center gap-3 px-2">
            <span className="grid size-10 place-items-center rounded-xl bg-coral">
              <FileVideo className="size-5" />
            </span>
            <span>
              <span className="block text-base font-semibold tracking-tight">Media Hub</span>
              <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">Local workspace</span>
            </span>
          </NavLink>
          <nav className="mt-8 hidden space-y-1 md:block">
            {links.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) => cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400 transition hover:bg-white/5 hover:text-white",
                  isActive && "bg-white/10 text-white",
                )}
              >
                <Icon className="size-[18px]" />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
        <div className="hidden rounded-2xl border border-white/10 bg-white/5 p-4 md:block">
          <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
            <ShieldCheck className="size-4" /> Local workspace
          </div>
          <p className="mt-2 text-xs leading-5 text-slate-400">Your videos and posts are stored on this computer.</p>
        </div>
        <NavLink to="/videos/new" className="grid size-10 place-items-center rounded-xl bg-coral md:hidden" aria-label="Add video">
          <Plus className="size-5" />
        </NavLink>
      </aside>
      <main className="min-w-0">
        <Outlet />
      </main>
      <nav className="fixed inset-x-3 bottom-3 z-40 flex justify-around rounded-2xl border border-white/60 bg-white/90 p-2 shadow-soft backdrop-blur md:hidden">
        {links.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => cn("flex min-w-0 flex-1 flex-col items-center gap-1 rounded-xl py-1 text-[9px] min-[380px]:text-[10px] text-slate-500", isActive && "bg-coral/10 text-coral") }>
            <Icon className="size-4" />{label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
