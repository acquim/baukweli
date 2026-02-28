import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth0 } from '@auth0/auth0-react'
import { DashboardLayout } from '@/components/DashboardLayout'
import { DashboardPage } from '@/pages/DashboardPage'
import { LiabilityPage } from '@/pages/LiabilityPage'
import { VendorPage } from '@/pages/VendorPage'
import { BuildingsPage } from '@/pages/BuildingsPage'
import { TicketDetailPage } from '@/pages/TicketDetailPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { TicketsPage } from '@/pages/TicketsPage'
import { CompliancePage } from '@/pages/CompliancePage'
import { OrganizationsPage } from '@/pages/OrganizationsPage'
import { LoginPage } from '@/pages/LoginPage'
import { ImportPage } from '@/pages/ImportPage'
import { OnboardingPage } from '@/pages/OnboardingPage'
import { ERPMappingPage } from '@/pages/ERPMappingPage'
import { setTokenGetter } from '@/lib/api'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading, getAccessTokenSilently } = useAuth0()

  // Set token getter synchronously before children render to avoid
  // race condition where useQuery fires before useEffect sets the getter
  if (isAuthenticated) {
    setTokenGetter(() => getAccessTokenSilently())
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-t-transparent" style={{ borderColor: 'var(--accent)', borderTopColor: 'transparent' }} />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}

function App() {

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="buildings" element={<BuildingsPage />} />
        <Route path="liability" element={<LiabilityPage />} />
        <Route path="tickets" element={<TicketsPage />} />
        <Route path="vendors" element={<VendorPage />} />
        <Route path="ticket/:ticketId" element={<TicketDetailPage />} />
        <Route path="compliance" element={<CompliancePage />} />
        <Route path="import" element={<ImportPage />} />
        <Route path="onboarding" element={<OnboardingPage />} />
        <Route path="erp-mapping" element={<ERPMappingPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="organizations" element={<OrganizationsPage />} />
      </Route>
    </Routes>
  )
}

export default App
