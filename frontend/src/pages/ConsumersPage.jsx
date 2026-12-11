import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { api } from '../services/api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, ErrorState, LoadingState } from '../components/StateFeedback'

export function ConsumersPage() {
  const [searchParams] = useSearchParams()
  const initialUploadId = searchParams.get('uploadId') || ''

  const [query, setQuery] = useState('')
  const [label, setLabel] = useState('')
  const [minScore, setMinScore] = useState('')
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async (targetPage = page) => {
    setLoading(true)
    setError(null)
    try {
      const params = { page: targetPage, page_size: 15 }
      if (query.trim()) params.q = query.trim()
      if (label) params.label = label
      if (minScore !== '') params.min_score = Number(minScore)
      if (initialUploadId) params.upload_id = Number(initialUploadId)
      const res = await api.getConsumers(params)
      setData(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load consumers.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(page)
  }, [page, label])

  const handleSearch = (e) => {
    e.preventDefault()
    setPage(1)
    load(1)
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Consumers</h2>
        <p className="text-sm text-slate-400">
          Search, filter by prediction status or risk score, and inspect individual consumption & SHAP explanations.
        </p>
      </div>

      <form
        onSubmit={handleSearch}
        className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4"
      >
        <div className="flex-1 min-w-[200px]">
          <label className="mb-1 block text-xs text-slate-400" htmlFor="search-id">
            Consumer ID
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" aria-hidden="true" />
            <input
              id="search-id"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. SGCC_SAMPLE_001"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="w-44">
          <label className="mb-1 block text-xs text-slate-400" htmlFor="filter-status">
            Status
          </label>
          <select
            id="filter-status"
            value={label}
            onChange={(e) => {
              setPage(1)
              setLabel(e.target.value)
            }}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
          >
            <option value="">All statuses</option>
            <option value="Suspicious">Suspicious</option>
            <option value="Not flagged">Not flagged</option>
            <option value="Unscorable">Unscorable</option>
          </select>
        </div>

        <div className="w-36">
          <label className="mb-1 block text-xs text-slate-400" htmlFor="filter-score">
            Min Score (0-100)
          </label>
          <input
            id="filter-score"
            type="number"
            min="0"
            max="100"
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            placeholder="0"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          className="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400"
        >
          Apply Filters
        </button>
      </form>

      {loading ? (
        <LoadingState message="Loading consumer predictions..." />
      ) : error ? (
        <ErrorState message={error} onRetry={() => load(page)} />
      ) : data.items.length === 0 ? (
        <EmptyState
          title="No matching consumers found"
          description="Try clearing filters or upload a CSV dataset first."
        />
      ) : (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-900 text-xs text-slate-400">
                  <th className="px-4 py-3 font-medium">Consumer ID</th>
                  <th className="px-4 py-3 font-medium">Batch</th>
                  <th className="px-4 py-3 font-medium">Risk Score</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Model Version</th>
                  <th className="px-4 py-3 font-medium text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 text-xs">
                {data.items.map((item) => (
                  <tr key={item.prediction_id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono font-medium text-slate-200">
                      {item.external_id}
                    </td>
                    <td className="px-4 py-3 text-slate-400">#{item.upload_id}</td>
                    <td className="px-4 py-3 font-semibold text-white">
                      {item.score !== null ? `${item.score} / 100` : 'N/A'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge label={item.label} />
                    </td>
                    <td className="px-4 py-3 text-slate-400">{item.model_version}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/consumers/${item.consumer_id}?predictionId=${item.prediction_id}`}
                        className="font-medium text-sky-400 hover:underline"
                      >
                        View Analysis →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
            <span>
              Showing page {data.page} of {data.total_pages} ({data.total} total records)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded border border-slate-700 px-2.5 py-1 text-slate-200 hover:bg-slate-800 disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Prev
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 rounded border border-slate-700 px-2.5 py-1 text-slate-200 hover:bg-slate-800 disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
