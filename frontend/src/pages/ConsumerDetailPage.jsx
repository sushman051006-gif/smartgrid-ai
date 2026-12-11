import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import {
  BarChart,
  Bar,
  CartesianGrid,
  Cell,
  LineChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowLeft, Info } from 'lucide-react'
import { api } from '../services/api'
import { StatusBadge } from '../components/StatusBadge'
import { ErrorState, LoadingState } from '../components/StateFeedback'

export function ConsumerDetailPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const predictionIdParam = searchParams.get('predictionId')

  const [detail, setDetail] = useState(null)
  const [explanation, setExplanation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [updatingStatus, setUpdatingStatus] = useState(false)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const d = await api.getConsumerDetail(id, predictionIdParam)
      setDetail(d)
      if (d.prediction?.id) {
        const exp = await api.getExplanation(d.prediction.id)
        setExplanation(exp)
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load consumer details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [id, predictionIdParam])

  const handleAlertUpdate = async (newStatus) => {
    if (!detail?.prediction?.id) return
    setUpdatingStatus(true)
    try {
      await api.updateAlertStatus(detail.prediction.id, newStatus)
      setDetail((prev) => ({
        ...prev,
        prediction: { ...prev.prediction, alert_status: newStatus },
      }))
    } finally {
      setUpdatingStatus(false)
    }
  }

  if (loading) return <LoadingState message="Loading consumption series and SHAP explanation..." />
  if (error) return <ErrorState message={error} onRetry={load} />

  const { consumer, prediction, coverage, readings } = detail
  const topShap = (explanation?.contributions || []).slice(0, 10).map((c) => ({
    ...c,
    absVal: Math.abs(c.contribution),
  }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <Link
            to="/consumers"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-sky-400 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Consumers
          </Link>
          <div className="flex items-center gap-3">
            <h2 className="text-2xl font-bold font-mono text-white">{consumer.external_id}</h2>
            <StatusBadge label={prediction.label} />
          </div>
          <p className="text-xs text-slate-400">
            Batch #{prediction.upload_id} | Model {prediction.model_version} | Selected threshold:{' '}
            {prediction.threshold ?? '—'}
          </p>
        </div>

        {prediction.alert_status && (
          <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs">
            <span className="text-slate-400">Review Status:</span>
            <select
              disabled={updatingStatus}
              value={prediction.alert_status}
              onChange={(e) => handleAlertUpdate(e.target.value)}
              className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-white focus:border-sky-500 focus:outline-none"
            >
              <option value="Pending Review">Pending Review</option>
              <option value="Confirmed Review">Confirmed Review</option>
              <option value="Dismissed">Dismissed</option>
            </select>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Model Risk Score</p>
          <p className="mt-1 text-3xl font-bold text-white">
            {prediction.score !== null ? `${prediction.score} / 100` : 'Unscorable'}
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            Prioritization signal only; not a calibrated theft probability.
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Data Coverage</p>
          <p className="mt-1 text-3xl font-bold text-white">
            {coverage.valid_days} / {coverage.total_days} days
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            Missingness: {(coverage.missing_fraction * 100).toFixed(1)}% (min required:{' '}
            {coverage.min_required_days} days)
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Review Recommendation</p>
          <p className="mt-1 text-sm font-semibold text-slate-100">
            {prediction.label === 'Suspicious'
              ? 'Inspect consumption & verify meter records'
              : prediction.label === 'Not flagged'
              ? 'No immediate anomaly review required'
              : 'Insufficient data — collect additional meter readings'}
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            Legitimate vacancy, outage, or meter faults may resemble anomalies.
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="text-sm font-semibold text-white">Daily Electricity Consumption</h3>
        <p className="mb-4 text-xs text-slate-400">
          Daily kWh readings over the recorded observation window (missing days appear as gaps).
        </p>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={readings} margin={{ top: 10, right: 20, left: 4, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="date"
                stroke="#94a3b8"
                fontSize={11}
                minTickGap={24}
                label={{ value: 'Date', position: 'insideBottom', offset: -12, fill: '#94a3b8', fontSize: 11 }}
              />
              <YAxis
                stroke="#94a3b8"
                fontSize={11}
                label={{ value: 'Consumption (kWh)', angle: -90, position: 'insideLeft', fill: '#94a3b8', fontSize: 11 }}
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f8fafc' }}
              />
              <Line
                type="monotone"
                dataKey="kwh"
                name="Daily kWh"
                stroke="#38bdf8"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-white">SHAP Feature Contributions (TreeExplainer)</h3>
          <p className="text-xs text-slate-400">
            Positive values increase the predicted risk score; negative values decrease it.
          </p>
        </div>

        {!explanation?.scorable ? (
          <div className="rounded-lg border border-amber-500/40 bg-amber-950/30 p-4 text-xs text-amber-200">
            {explanation?.message || 'Record is Unscorable; SHAP explanation is unavailable.'}
          </div>
        ) : (
          <>
            <div className="flex items-start gap-2.5 rounded-lg border border-sky-500/30 bg-sky-950/30 p-3.5 text-xs text-sky-100">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" aria-hidden="true" />
              <p className="leading-relaxed">{explanation.plain_language_summary}</p>
            </div>

            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={topShap}
                  layout="vertical"
                  margin={{ top: 5, right: 24, left: 120, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    type="number"
                    stroke="#94a3b8"
                    fontSize={11}
                    label={{
                      value: 'SHAP Contribution (Positive-Class Probability)',
                      position: 'insideBottom',
                      offset: -12,
                      fill: '#94a3b8',
                      fontSize: 11,
                    }}
                  />
                  <YAxis type="category" dataKey="feature" stroke="#cbd5e1" fontSize={11} width={115} />
                  <ReferenceLine x={0} stroke="#64748b" />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f8fafc' }}
                    formatter={(val) => [Number(val).toFixed(4), 'SHAP Contribution']}
                  />
                  <Bar dataKey="contribution" name="SHAP Contribution" radius={[0, 4, 4, 0]}>
                    {topShap.map((entry, idx) => (
                      <Cell key={idx} fill={entry.contribution >= 0 ? '#f43f5e' : '#10b981'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="pb-2 font-medium">Feature</th>
                    <th className="pb-2 font-medium">Description</th>
                    <th className="pb-2 font-medium text-right">Value</th>
                    <th className="pb-2 font-medium text-right">SHAP Contribution</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {explanation.contributions.map((c) => (
                    <tr key={c.feature}>
                      <td className="py-2 font-mono text-slate-200">{c.feature}</td>
                      <td className="py-2 text-slate-400">{c.description}</td>
                      <td className="py-2 text-right font-mono text-slate-200">
                        {c.feature_value !== null ? c.feature_value : 'imputed'}
                      </td>
                      <td
                        className={`py-2 text-right font-mono font-semibold ${
                          c.contribution >= 0 ? 'text-rose-400' : 'text-emerald-400'
                        }`}
                      >
                        {c.contribution >= 0 ? `+${c.contribution.toFixed(4)}` : c.contribution.toFixed(4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
