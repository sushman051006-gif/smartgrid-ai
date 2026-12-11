import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AlertTriangle, ArrowRight, CheckCircle2, Cpu, HelpCircle, Users } from 'lucide-react'
import { api } from '../services/api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, ErrorState, LoadingState } from '../components/StateFeedback'

export function DashboardPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getDashboard()
      setData(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load dashboard.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (loading) return <LoadingState message="Loading SmartGrid AI dashboard..." />
  if (error) return <ErrorState message={error} onRetry={load} />

  const { counts, risk_distribution, recent_predictions, model } = data

  const kpis = [
    {
      label: 'Total Analysed Records',
      value: counts.total_predictions,
      icon: Users,
      accent: 'text-sky-400',
    },
    {
      label: 'Suspicious (Flagged)',
      value: counts.suspicious,
      icon: AlertTriangle,
      accent: 'text-rose-400',
    },
    {
      label: 'Not Flagged',
      value: counts.not_flagged,
      icon: CheckCircle2,
      accent: 'text-emerald-400',
    },
    {
      label: 'Unscorable (Insufficient Data)',
      value: counts.unscorable,
      icon: HelpCircle,
      accent: 'text-amber-400',
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Monitoring Dashboard</h2>
          <p className="text-sm text-slate-400">
            Real persisted analysis counts, risk distribution, and recent predictions.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs">
          <Cpu className="h-4 w-4 text-sky-400" aria-hidden="true" />
          <span className="text-slate-300">
            Model:{' '}
            <strong className="text-white">
              {model.loaded ? `${model.version} (threshold ${model.threshold})` : 'Not loaded'}
            </strong>
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((item) => {
          const Icon = item.icon
          return (
            <div
              key={item.label}
              className="rounded-xl border border-slate-800 bg-slate-900/70 p-5"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{item.label}</span>
                <Icon className={`h-4 w-4 ${item.accent}`} aria-hidden="true" />
              </div>
              <p className="mt-2 text-3xl font-bold text-white">{item.value.toLocaleString()}</p>
            </div>
          )
        })}
      </div>

      {counts.total_predictions === 0 ? (
        <EmptyState
          title="No consumer analyses recorded yet"
          description="Upload a daily smart-meter CSV (or download the anonymized SGCC held-out sample) on the Dataset Upload page to run detection."
          action={
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400"
            >
              Go to Dataset Upload
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Risk Score Distribution</h3>
            <p className="mb-4 text-xs text-slate-400">
              Count of scorable consumers across 0–100 model risk score bands.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={risk_distribution} margin={{ top: 10, right: 16, left: 0, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    dataKey="range"
                    stroke="#94a3b8"
                    fontSize={12}
                    label={{ value: 'Risk Score Band (0-100)', position: 'insideBottom', offset: -12, fill: '#94a3b8', fontSize: 11 }}
                  />
                  <YAxis
                    stroke="#94a3b8"
                    fontSize={12}
                    allowDecimals={false}
                    label={{ value: 'Consumers', angle: -90, position: 'insideLeft', fill: '#94a3b8', fontSize: 11 }}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f8fafc' }}
                  />
                  <Bar dataKey="count" name="Consumers" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-white">Recent Activity</h3>
                <p className="text-xs text-slate-400">Latest scored consumer records</p>
              </div>
              <Link to="/consumers" className="text-xs font-medium text-sky-400 hover:underline">
                View all
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="pb-2 font-medium">Consumer</th>
                    <th className="pb-2 font-medium">Score</th>
                    <th className="pb-2 font-medium">Status</th>
                    <th className="pb-2 font-medium text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {recent_predictions.map((row) => (
                    <tr key={row.prediction_id} className="hover:bg-slate-800/40">
                      <td className="py-2.5 font-mono text-slate-200">{row.external_id}</td>
                      <td className="py-2.5 text-slate-200">
                        {row.score !== null ? `${row.score} / 100` : '—'}
                      </td>
                      <td className="py-2.5">
                        <StatusBadge label={row.label} />
                      </td>
                      <td className="py-2.5 text-right">
                        <Link
                          to={`/consumers/${row.consumer_id}?predictionId=${row.prediction_id}`}
                          className="text-sky-400 hover:underline"
                        >
                          Inspect
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
