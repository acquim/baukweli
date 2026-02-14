import { useState, FormEvent } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { Navigate } from 'react-router-dom'
import { Building2 } from 'lucide-react'

interface DiscoverResponse {
  sso: boolean
  organization_name?: string
  auth0_org_id?: string
}

export function LoginPage() {
  const { loginWithRedirect, isAuthenticated, isLoading } = useAuth0()

  const [email, setEmail] = useState('')
  const [isDiscovering, setIsDiscovering] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [ssoInfo, setSsoInfo] = useState<DiscoverResponse | null>(null)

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

  const handleDiscover = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setSsoInfo(null)

    const trimmed = email.trim()
    if (!trimmed) {
      setError('Please enter your email address.')
      return
    }

    setIsDiscovering(true)
    try {
      const res = await fetch('/api/v1/auth/discover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: trimmed }),
      })

      if (!res.ok) {
        throw new Error(`Server error: ${res.status}`)
      }

      const data: DiscoverResponse = await res.json()
      setSsoInfo(data)

      if (data.sso && data.auth0_org_id) {
        await loginWithRedirect({
          authorizationParams: {
            organization: data.auth0_org_id,
            login_hint: trimmed,
          },
        })
      } else {
        await loginWithRedirect({
          authorizationParams: {
            login_hint: trimmed,
          },
        })
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unable to reach the server. Please try again.'
      setError(message)
      setIsDiscovering(false)
    }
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

        <form onSubmit={handleDiscover} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="email"
              className="text-xs font-medium"
              style={{ color: 'var(--text-muted)' }}
            >
              Email address
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              autoComplete="email"
              autoFocus
              disabled={isDiscovering}
              className="w-full py-2.5 px-3 rounded-lg text-sm outline-none transition-colors"
              style={{
                backgroundColor: 'var(--bg-primary)',
                color: 'var(--text-primary)',
                border: '1px solid var(--border)',
              }}
            />
          </div>

          {error && (
            <p className="text-xs" style={{ color: '#ef4444' }}>
              {error}
            </p>
          )}

          {ssoInfo?.sso && ssoInfo.organization_name && (
            <p className="text-xs text-center" style={{ color: 'var(--accent)' }}>
              Signing in via {ssoInfo.organization_name}...
            </p>
          )}

          <button
            type="submit"
            disabled={isDiscovering}
            className="w-full py-2.5 px-4 rounded-lg text-sm font-medium transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
            style={{
              backgroundColor: 'var(--accent)',
              color: '#fff',
            }}
          >
            {isDiscovering ? 'Checking...' : 'Continue'}
          </button>
        </form>
      </div>
    </div>
  )
}
