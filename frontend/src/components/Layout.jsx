import { NavLink, Outlet } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  FileSpreadsheet,
  LayoutDashboard,
  ShieldAlert,
  Users,
  Zap,
} from 'lucide-react'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/upload', label: 'Dataset Upload', icon: FileSpreadsheet },
  { to: '/consumers', label: 'Consumers', icon: Users },
  { to: '/metrics', label: 'Model Performance', icon: BarChart3 },
  { to: '/reports', label: 'Reports & Alerts', icon: ShieldAlert },
]

export function Layout() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col lg:flex-row">
      <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-800 bg-slate-900/80 flex flex-col">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-800">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 border border-sky-500/30">
            <Zap className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-white">SmartGrid AI</h1>
            <p className="text-[11px] text-slate-400">Explainable Anomaly Triage</p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-x-auto lg:overflow-visible flex lg:block gap-1">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium whitespace-nowrap transition-colors ${
                    isActive
                      ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>

        <div className="hidden lg:block p-4 border-t border-slate-800 text-xs text-slate-400 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-300 font-medium">
            <Activity className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
            Decision-Support Prototype
          </div>
          <p className="leading-relaxed">
            Suspicious scores prioritize manual meter review; they are not proof of theft.
          </p>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full">
        <Outlet />
      </main>
    </div>
  )
}
