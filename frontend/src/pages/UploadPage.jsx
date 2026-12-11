import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Play,
  UploadCloud,
} from 'lucide-react'
import { api } from '../services/api'

export function UploadPage() {
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [predicting, setPredicting] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [predictResult, setPredictResult] = useState(null)
  const [error, setError] = useState(null)

  const handleFileChange = (selected) => {
    setError(null)
    setUploadResult(null)
    setPredictResult(null)
    setFile(selected || null)
  }

  const handleUpload = async () => {
    if (!file) return
    setUploading(true)
    setError(null)
    setPredictResult(null)
    try {
      const res = await api.uploadCsv(file)
      setUploadResult(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'CSV upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const handlePredict = async () => {
    if (!uploadResult) return
    setPredicting(true)
    setError(null)
    try {
      const res = await api.runPredict(uploadResult.upload_id)
      setPredictResult(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Prediction run failed.')
    } finally {
      setPredicting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Dataset Upload & Analysis</h2>
          <p className="text-sm text-slate-400">
            Upload daily smart-meter kWh readings in CSV format to validate coverage and run anomaly scoring.
          </p>
        </div>
        <a
          href={api.getSampleDownloadUrl()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <Download className="h-4 w-4 text-sky-400" aria-hidden="true" />
          Download Held-Out Sample CSV
        </a>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
          <label
            htmlFor="csv-upload"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault()
              if (e.dataTransfer.files?.[0]) {
                handleFileChange(e.dataTransfer.files[0])
              }
            }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/60 p-8 text-center transition-colors hover:border-sky-500/60"
          >
            <UploadCloud className="mb-3 h-10 w-10 text-sky-400" aria-hidden="true" />
            <p className="text-sm font-semibold text-white">
              {file ? file.name : 'Drag & drop a CSV file here, or click to browse'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {file
                ? `${(file.size / 1024).toFixed(1)} KB selected`
                : 'Required: CONS_NO column + chronological daily kWh date columns'}
            </p>
            <input
              id="csv-upload"
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => handleFileChange(e.target.files?.[0])}
            />
          </label>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={!file || uploading}
              onClick={handleUpload}
              className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
              {uploading ? 'Validating & Uploading...' : '1. Validate & Upload CSV'}
            </button>

            <button
              type="button"
              disabled={!uploadResult || predicting}
              onClick={handlePredict}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              {predicting ? 'Running Random Forest...' : '2. Run Detection Analysis'}
            </button>
          </div>

          {error && (
            <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/40 p-4 text-xs text-rose-200">
              <strong className="font-semibold">Validation / Processing Error: </strong>
              {error}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3 text-xs text-slate-300">
          <h3 className="text-sm font-semibold text-white">CSV Format Specification</h3>
          <ul className="space-y-2 list-disc pl-4 text-slate-400">
            <li>
              <code className="text-slate-200">CONS_NO</code>: Unique non-empty consumer identifier per row.
            </li>
            <li>
              <code className="text-slate-200">FLAG</code>: Optional; ignored during inference.
            </li>
            <li>
              <strong className="text-slate-200">Date columns</strong>: Chronological daily kWh readings (latest 90-day window used).
            </li>
            <li>
              <strong className="text-slate-200">Missing vs Zero</strong>: Blank cells are treated as missing; <code className="text-slate-200">0</code> is a valid reading. Negative or non-numeric cells are rejected.
            </li>
            <li>
              <strong className="text-slate-200">Coverage</strong>: Consumers with fewer than 45 valid readings in the 90-day window are marked <em>Unscorable</em>.
            </li>
          </ul>
        </div>
      </div>

      {uploadResult && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-emerald-400 text-sm font-semibold">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              Upload #{uploadResult.upload_id} validated ({uploadResult.row_count} consumers,{' '}
              {uploadResult.date_columns_count} date columns)
            </div>
          </div>

          {uploadResult.warnings?.length > 0 && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-950/30 p-3 text-xs text-amber-200 space-y-1">
              {uploadResult.warnings.map((w, i) => (
                <div key={i} className="flex items-center gap-2">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  {Object.keys(uploadResult.preview[0] || {}).map((col) => (
                    <th key={col} className="pb-2 pr-4 font-medium">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {uploadResult.preview.map((row, idx) => (
                  <tr key={idx}>
                    {Object.entries(row).map(([k, val]) => (
                      <td key={k} className="py-2 pr-4 font-mono text-slate-300">
                        {val === null ? <span className="text-slate-500">missing</span> : val}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {predictResult && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/20 p-5 space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="text-base font-semibold text-white">
                Analysis Complete — Batch #{predictResult.upload_id}
              </h3>
              <p className="text-xs text-slate-300">
                Model {predictResult.model_version} | Threshold: {predictResult.threshold}
              </p>
            </div>
            <Link
              to={`/consumers?uploadId=${predictResult.upload_id}`}
              className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
            >
              Inspect Scored Consumers
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
            <div className="rounded-lg bg-slate-900/80 p-3">
              <span className="text-slate-400">Total</span>
              <p className="mt-1 text-lg font-bold text-white">{predictResult.total_consumers}</p>
            </div>
            <div className="rounded-lg bg-slate-900/80 p-3">
              <span className="text-rose-300">Suspicious</span>
              <p className="mt-1 text-lg font-bold text-rose-400">{predictResult.suspicious_count}</p>
            </div>
            <div className="rounded-lg bg-slate-900/80 p-3">
              <span className="text-emerald-300">Not Flagged</span>
              <p className="mt-1 text-lg font-bold text-emerald-400">{predictResult.not_flagged_count}</p>
            </div>
            <div className="rounded-lg bg-slate-900/80 p-3">
              <span className="text-amber-300">Unscorable</span>
              <p className="mt-1 text-lg font-bold text-amber-400">{predictResult.unscorable_count}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
