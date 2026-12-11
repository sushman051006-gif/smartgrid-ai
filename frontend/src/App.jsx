import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { DashboardPage } from './pages/DashboardPage'
import { UploadPage } from './pages/UploadPage'
import { ConsumersPage } from './pages/ConsumersPage'
import { ConsumerDetailPage } from './pages/ConsumerDetailPage'
import { ModelPerformancePage } from './pages/ModelPerformancePage'
import { ReportsAlertsPage } from './pages/ReportsAlertsPage'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="upload" element={<UploadPage />} />
          <Route path="consumers" element={<ConsumersPage />} />
          <Route path="consumers/:id" element={<ConsumerDetailPage />} />
          <Route path="metrics" element={<ModelPerformancePage />} />
          <Route path="reports" element={<ReportsAlertsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
