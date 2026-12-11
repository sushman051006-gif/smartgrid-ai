import { useEffect, useState } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../services/api'
import { ErrorState, LoadingState } from '../components/StateFeedback'

export function ModelPerformancePage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getMetrics()
      setData(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load model metrics.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (loading) return <LoadingState message="Loading held-out model evaluation metrics..." />
  if (error) return <ErrorState message={error} onRetry={load} />

  const { config, metrics } = data
  const modelsList = Object.entries(metrics.models || {})
  const rf = metrics.models?.random_forest

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Model Performance & Evaluation</h2>
        <p className="text-sm text-slate-400">
          Measured on the untouched 15% held-out SGCC test split. Threshold selected on validation split only.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 text-xs">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <span className="text-slate-400">Deployed Model</span>
          <p className="mt-1 text-base font-bold text-white">{config.algorithm}</p>
          <p className="text-slate-400">{config.model_version}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <span className="text-slate-400">Observation Window</span>
          <p className="mt-1 text-base font-bold text-white">{config.observation_window_days} days</p>
          <p className="text-slate-400">Min valid days: {config.min_valid_days}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <span className="text-slate-400">Validation Threshold</span>
          <p className="mt-1 text-base font-bold text-white">{config.selected_threshold}</p>
          <p className="text-slate-400">Val F1: {config.validation_f1_at_threshold}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <span className="text-slate-400">Test Support (Scorable)</span>
          <p className="mt-1 text-base font-bold text-white">
            {metrics.splits?.test_scorable?.toLocaleString()} consumers
          </p>
          <p className="text-slate-400">
            Positives: {rf?.support?.positive} | Negatives: {rf?.support?.negative}
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-3 text-sm font-semibold text-white">Held-Out Test Comparison</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2.5 font-medium">Model</th>
                <th className="pb-2.5 font-medium text-right">Threshold</th>
                <th className="pb-2.5 font-medium text-right">Accuracy</th>
                <th className="pb-2.5 font-medium text-right">Precision</th>
                <th className="pb-2.5 font-medium text-right">Recall</th>
                <th className="pb-2.5 font-medium text-right">F1 Score</th>
                <th className="pb-2.5 font-medium text-right">ROC-AUC</th>
                <th className="pb-2.5 font-medium text-right">Avg Precision</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {modelsList.map(([key, m]) => (
                <tr key={key} className={key === 'random_forest' ? 'bg-sky-500/10' : ''}>
                  <td className="py-3 font-medium text-white">{m.display_name}</td>
                  <td className="py-3 text-right font-mono text-slate-300">{m.threshold}</td>
                  <td className="py-3 text-right font-mono text-slate-200">{m.accuracy}</td>
                  <td className="py-3 text-right font-mono text-slate-200">{m.precision}</td>
                  <td className="py-3 text-right font-mono text-slate-200">{m.recall}</td>
                  <td className="py-3 text-right font-mono font-semibold text-sky-300">{m.f1}</td>
                  <td className="py-3 text-right font-mono text-slate-200">{m.roc_auc}</td>
                  <td className="py-3 text-right font-mono text-slate-200">{m.average_precision}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {rf && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Random Forest Confusion Matrix</h3>
            <p className="mb-4 text-xs text-slate-400">Held-out test set counts</p>
            <div className="grid grid-cols-2 gap-3 text-center text-xs">
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/30 p-4">
                <p className="text-slate-400">True Negative</p>
                <p className="mt-1 text-2xl font-bold text-emerald-300">
                  {rf.confusion_matrix.tn.toLocaleString()}
                </p>
              </div>
              <div className="rounded-lg border border-amber-500/30 bg-amber-950/30 p-4">
                <p className="text-slate-400">False Positive</p>
                <p className="mt-1 text-2xl font-bold text-amber-300">
                  {rf.confusion_matrix.fp.toLocaleString()}
                </p>
              </div>
              <div className="rounded-lg border border-rose-500/30 bg-rose-950/30 p-4">
                <p className="text-slate-400">False Negative</p>
                <p className="mt-1 text-2xl font-bold text-rose-300">
                  {rf.confusion_matrix.fn.toLocaleString()}
                </p>
              </div>
              <div className="rounded-lg border border-sky-500/30 bg-sky-950/30 p-4">
                <p className="text-slate-400">True Positive</p>
                <p className="mt-1 text-2xl font-bold text-sky-300">
                  {rf.confusion_matrix.tp.toLocaleString()}
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">ROC Curve (Random Forest)</h3>
            <p className="mb-3 text-xs text-slate-400">ROC-AUC: {rf.roc_auc}</p>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rf.roc_curve || []} margin={{ top: 5, right: 12, left: 0, bottom: 18 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    dataKey="fpr"
                    type="number"
                    domain={[0, 1]}
                    stroke="#94a3b8"
                    fontSize={11}
                    label={{ value: 'False Positive Rate', position: 'insideBottom', offset: -10, fill: '#94a3b8', fontSize: 10 }}
                  />
                  <YAxis
                    domain={[0, 1]}
                    stroke="#94a3b8"
                    fontSize={11}
                    label={{ value: 'True Positive Rate', angle: -90, position: 'insideLeft', fill: '#94a3b8', fontSize: 10 }}
                  />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f8fafc' }} />
                  <Line type="monotone" dataKey="tpr" stroke="#38bdf8" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Precision-Recall Curve</h3>
            <p className="mb-3 text-xs text-slate-400">Average Precision: {rf.average_precision}</p>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rf.pr_curve || []} margin={{ top: 5, right: 12, left: 0, bottom: 18 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    dataKey="recall"
                    type="number"
                    domain={[0, 1]}
                    stroke="#94a3b8"
                    fontSize={11}
                    label={{ value: 'Recall', position: 'insideBottom', offset: -10, fill: '#94a3b8', fontSize: 10 }}
                  />
                  <YAxis
                    domain={[0, 1]}
                    stroke="#94a3b8"
                    fontSize={11}
                    label={{ value: 'Precision', angle: -90, position: 'insideLeft', fill: '#94a3b8', fontSize: 10 }}
                  />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f8fafc' }} />
                  <Line type="monotone" dataKey="precision" stroke="#10b981" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
