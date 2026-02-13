import { Routes, Route } from 'react-router-dom'
import { DashboardLayout } from '@/components/DashboardLayout'
import { DashboardPage } from '@/pages/DashboardPage'
import { LiabilityPage } from '@/pages/LiabilityPage'
import { VendorPage } from '@/pages/VendorPage'
import { TicketDetailPage } from '@/pages/TicketDetailPage'

function App() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="liability" element={<LiabilityPage />} />
        <Route path="vendors" element={<VendorPage />} />
        <Route path="ticket/:ticketId" element={<TicketDetailPage />} />
      </Route>
    </Routes>
  )
}

export default App
