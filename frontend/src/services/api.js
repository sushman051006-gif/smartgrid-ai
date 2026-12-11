import axios from 'axios'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
})

export const api = {
  getHealth: () => client.get('/health').then((r) => r.data),
  getDashboard: () => client.get('/dashboard').then((r) => r.data),
  uploadCsv: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return client
      .post('/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data)
  },
  runPredict: (uploadId) =>
    client.post('/predict', { upload_id: uploadId }).then((r) => r.data),
  getConsumers: (params) =>
    client.get('/consumers', { params }).then((r) => r.data),
  getConsumerDetail: (consumerId, predictionId) =>
    client
      .get(`/consumers/${consumerId}`, {
        params: predictionId ? { prediction_id: predictionId } : {},
      })
      .then((r) => r.data),
  getExplanation: (predictionId) =>
    client.get(`/explain/${predictionId}`).then((r) => r.data),
  getMetrics: () => client.get('/metrics').then((r) => r.data),
  getAlerts: (status) =>
    client.get('/alerts', { params: status ? { status } : {} }).then((r) => r.data),
  updateAlertStatus: (predictionId, status) =>
    client.patch(`/alerts/${predictionId}`, { status }).then((r) => r.data),
  getSampleDownloadUrl: () => `${API_BASE_URL}/sample/download`,
  getExportUrl: (params = {}) => {
    const qs = new URLSearchParams()
    if (params.label !== undefined) qs.set('label', params.label)
    if (params.alert_status) qs.set('alert_status', params.alert_status)
    if (params.upload_id) qs.set('upload_id', String(params.upload_id))
    return `${API_BASE_URL}/reports/export?${qs.toString()}`
  },
}
