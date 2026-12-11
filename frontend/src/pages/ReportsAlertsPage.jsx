import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Download } from 'lucide-react'
import { api } from '../services/api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, ErrorState, LoadingState } from '../components/StateFeedback'

export function ReportsAlertsPage() {
  const [statusFilter, setStatusFilter] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async (status = statusFilter) => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getAlerts(status)
      setData(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load alerts.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(statusFilter)
  }, [statusFilter])

  const handleStatusChange = async (predictionId, nextStatus) => {
    try {
      await api.updateAlertStatus(predictionId, nextStatus)
      load(statusFilter)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to update alert status.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Reports & Alerts</h2>
          <p className="text-sm text-slate-400">
            Review flagged consumers, track manual inspection status, and export formula-safe CSV reports.
          </p>
        </div>

        <a
          href={api.getExportUrl({ label: 'Suspicious', alert_status: statusFilter })}
          className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          Export Filtered CSV
        </a>
      </div>

      <div className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4 text-xs">
        <label htmlFor="alert-filter" className="text-slate-400 font-medium">
          Review Status Filter:
        </label>
        <select
          id="alert-filter"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-white focus:border-sky-500 focus:outline-none"
        >
          <option value="">All Flagged Alerts</option>
          <option value="Pending Review">Pending Review</option>
          <option value="Confirmed Review">Confirmed Review</option>
          <option value="Dismissed">Dismissed</option>
        </select>
      </div>

      {loading ? (
        <LoadingState message="Loading flagged consumer alerts..." />
      ) : error ? (
        <ErrorState message={error} onRetry={() => load(statusFilter)} />
      ) : data.items.length === 0 ? (
        <EmptyState
          title="No flagged alerts found"
          description="Upload and score a dataset to generate prioritized review alerts."
        />
      ) : (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-900 text-slate-400">
                  <th className="px-4 py-3 font-medium">Consumer ID</th>
                  <th className="px-4 py-3 font-medium">Batch</th>
                  <th className="px-4 py-3 font-medium">Risk Score</th>
                  <th className="px-4 py-3 font-medium">Prediction</th>
                  <th className="px-4 py-3 font-medium">Review Status</th>
                  <th className="px-4 py-3 font-medium text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.items.map((item) => (
                  <tr key={item.alert_id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono font-medium text-slate-200">
                      {item.external_id}
                    </td>
                    <td className="px-4 py-3 text-slate-400">#{item.upload_id}</td>
                    <td className="px-4 py-3 font-semibold text-white">{item.score} / 100</td>
                    <td className="px-4 py-3">
                      <StatusBadge label={item.label} />
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={item.alert_status}
                        onChange={(e) => handleStatusChange(item.prediction_id, e.target.value)}
                        className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-white focus:border-sky-500 focus:outline-none"
                      >
                        <option value="Pending Review">Pending Review</option>
                        <option value="Confirmed Review">Confirmed Review</option>
                        <option value="Dismissed">Dismissed</option>
                      </select>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/consumers/${item.consumer_id}?predictionId=${item.prediction_id}`}
                        className="font-medium text-sky-400 hover:underline"
                      >
                        SHAP & Chart →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
