import { useAuth0 } from '@auth0/auth0-react'
import { Navigate } from 'react-router-dom'
import { Building2 } from 'lucide-react'

export function LoginPage() {
  const { loginWithRedirect, isAuthenticated, isLoading } = useAuth0()

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-t-transparent" style={{ borderColor: 'var(--accent)', borderTopColor: 'transparent' }} />
      </div>
    )
  }

  if (isAuthenticated) {
    return <Navigate to="/" replace />
  }

  return (
    <div
      className="flex items-center justify-center min-h-screen"
      style={{ backgroundColor: 'var(--bg-primary)' }}
    >
      <div
        className="w-full max-w-sm p-8 rounded-xl border"
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border)',
        }}
      >
        <div className="flex flex-col items-center gap-4 mb-8">
          <Building2 size={40} style={{ color: 'var(--accent)' }} />
          <h1
            className="text-xl font-semibold"
            style={{ color: 'var(--text-primary)' }}
          >
            HMI Dashboard
          </h1>
          <p
            className="text-sm text-center"
            style={{ color: 'var(--text-muted)' }}
          >
            Property Maintenance Interface
          </p>
        </div>
        <button
          onClick={() => loginWithRedirect()}
          className="w-full py-2.5 px-4 rounded-lg text-sm font-medium transition-colors cursor-pointer"
          style={{
            backgroundColor: 'var(--accent)',
            color: '#fff',
          }}
        >
          Sign In
        </button>
      </div>
    </div>
  )
}
