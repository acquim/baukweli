import { useState, FormEvent } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { Navigate } from 'react-router-dom'

interface DiscoverResponse {
  sso: boolean
  organization_name?: string
  auth0_org_id?: string
}

function BaukweliLogo({ width = 280 }: { width?: number }) {
  const height = width * (600 / 800);
  return (
    <svg viewBox="0 0 800 600" width={width} height={height}>
      <defs>
        <filter id="cyanGlow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="6" result="blur"/>
          <feFlood floodColor="#00F2FF" floodOpacity="0.6" result="color"/>
          <feComposite in="color" in2="blur" operator="in" result="shadow"/>
          <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="lineGlow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2" result="blur"/>
          <feFlood floodColor="#00F2FF" floodOpacity="0.35" result="color"/>
          <feComposite in="color" in2="blur" operator="in" result="shadow"/>
          <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="cubeGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="12" result="blur"/>
          <feFlood floodColor="#00F2FF" floodOpacity="0.12" result="color"/>
          <feComposite in="color" in2="blur" operator="in" result="shadow"/>
          <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <linearGradient id="topFace" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#2A3F52"/><stop offset="100%" stopColor="#1A2B3C"/>
        </linearGradient>
        <linearGradient id="leftFace" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#142230"/><stop offset="100%" stopColor="#0E1A26"/>
        </linearGradient>
        <linearGradient id="rightFace" x1="100%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#1E3344"/><stop offset="100%" stopColor="#152636"/>
        </linearGradient>
        <clipPath id="clipTop"><polygon points="400,125 540,205 400,285 260,205"/></clipPath>
        <clipPath id="clipLeft"><polygon points="260,205 400,285 400,425 260,345"/></clipPath>
        <clipPath id="clipRight"><polygon points="400,285 540,205 540,345 400,425"/></clipPath>
      </defs>

      {/* Cube */}
      <g filter="url(#cubeGlow)">
        <polygon points="400,125 540,205 400,285 260,205" fill="url(#topFace)" opacity="0.95"/>
        <polygon points="260,205 400,285 400,425 260,345" fill="url(#leftFace)" opacity="0.95"/>
        <polygon points="400,285 540,205 540,345 400,425" fill="url(#rightFace)" opacity="0.95"/>
      </g>
      <g stroke="#00F2FF" strokeOpacity="0.3" strokeWidth="1.2" fill="none">
        <line x1="400" y1="125" x2="540" y2="205"/><line x1="540" y1="205" x2="400" y2="285"/>
        <line x1="400" y1="285" x2="260" y2="205"/><line x1="260" y1="205" x2="400" y2="125"/>
        <line x1="260" y1="205" x2="260" y2="345"/><line x1="260" y1="345" x2="400" y2="425"/>
        <line x1="400" y1="285" x2="400" y2="425"/><line x1="540" y1="205" x2="540" y2="345"/>
        <line x1="540" y1="345" x2="400" y2="425"/>
      </g>

      {/* Circuit patterns - top face */}
      <g clipPath="url(#clipTop)" filter="url(#lineGlow)">
        <line x1="295" y1="185" x2="435" y2="265" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <line x1="330" y1="165" x2="470" y2="245" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <line x1="365" y1="145" x2="505" y2="225" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <line x1="330" y1="225" x2="470" y2="145" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <line x1="365" y1="245" x2="505" y2="165" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <line x1="295" y1="245" x2="435" y2="165" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25"/>
        <polyline points="310,210 350,190 350,170 400,195" stroke="#00F2FF" strokeWidth="1" strokeOpacity="0.5" fill="none"/>
        <polyline points="400,195 450,220 490,200" stroke="#00F2FF" strokeWidth="1" strokeOpacity="0.5" fill="none"/>
        <polyline points="370,230 400,215 430,230" stroke="#00F2FF" strokeWidth="1" strokeOpacity="0.4" fill="none"/>
        <circle cx="350" cy="190" r="2" fill="#00F2FF" opacity="0.6"/>
        <circle cx="400" cy="195" r="2" fill="#00F2FF" opacity="0.6"/>
        <circle cx="450" cy="220" r="2" fill="#00F2FF" opacity="0.6"/>
        <circle cx="350" cy="170" r="1.5" fill="#00F2FF" opacity="0.4"/>
      </g>

      {/* Circuit patterns - left face */}
      <g clipPath="url(#clipLeft)" filter="url(#lineGlow)">
        <line x1="300" y1="230" x2="300" y2="330" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="330" y1="245" x2="330" y2="355" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="360" y1="260" x2="360" y2="380" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="265" y1="260" x2="395" y2="340" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <line x1="265" y1="290" x2="395" y2="370" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <line x1="265" y1="320" x2="395" y2="400" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <polyline points="285,250 285,280 310,295 310,330 340,345" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.45" fill="none"/>
        <polyline points="340,275 370,290 370,340 385,350" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.35" fill="none"/>
        <circle cx="285" cy="280" r="1.5" fill="#00F2FF" opacity="0.5"/>
        <circle cx="310" cy="295" r="1.5" fill="#00F2FF" opacity="0.5"/>
        <circle cx="310" cy="330" r="1.5" fill="#00F2FF" opacity="0.4"/>
        <circle cx="370" cy="290" r="1.5" fill="#00F2FF" opacity="0.4"/>
      </g>

      {/* Circuit patterns - right face */}
      <g clipPath="url(#clipRight)" filter="url(#lineGlow)">
        <line x1="440" y1="260" x2="440" y2="380" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="470" y1="245" x2="470" y2="355" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="500" y1="230" x2="500" y2="330" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2"/>
        <line x1="405" y1="340" x2="535" y2="260" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <line x1="405" y1="370" x2="535" y2="290" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <line x1="405" y1="400" x2="535" y2="320" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.15"/>
        <polyline points="415,350 445,335 445,290 475,275" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.45" fill="none"/>
        <polyline points="460,360 490,345 490,300 515,285" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.45" fill="none"/>
        <circle cx="445" cy="335" r="1.5" fill="#00F2FF" opacity="0.5"/>
        <circle cx="445" cy="290" r="1.5" fill="#00F2FF" opacity="0.4"/>
        <circle cx="490" cy="345" r="1.5" fill="#00F2FF" opacity="0.4"/>
        <circle cx="490" cy="300" r="1.5" fill="#00F2FF" opacity="0.4"/>
      </g>

      {/* Intelligence node */}
      <g filter="url(#cyanGlow)">
        <circle cx="540" cy="205" r="7" fill="#00F2FF" opacity="0.9"/>
        <circle cx="540" cy="205" r="4" fill="#FFFFFF" opacity="0.85"/>
      </g>
      <circle cx="540" cy="205" r="12" fill="none" stroke="#00F2FF" strokeWidth="1" opacity="0.35"/>
      <circle cx="540" cy="205" r="18" fill="none" stroke="#00F2FF" strokeWidth="0.5" opacity="0.15"/>

      {/* Data emanation */}
      <g stroke="#00F2FF" strokeWidth="0.7" opacity="0.3">
        <line x1="552" y1="198" x2="565" y2="190"/>
        <line x1="555" y1="205" x2="570" y2="205"/>
        <line x1="552" y1="212" x2="565" y2="220"/>
      </g>
      <circle cx="565" cy="190" r="1.2" fill="#00F2FF" opacity="0.4"/>
      <circle cx="570" cy="205" r="1.2" fill="#00F2FF" opacity="0.4"/>
      <circle cx="565" cy="220" r="1.2" fill="#00F2FF" opacity="0.4"/>

      {/* Wordmark */}
      <text x="400" y="490" textAnchor="middle" fontFamily="'IBM Plex Sans', 'Helvetica Neue', sans-serif" fontWeight="600" fontSize="42" letterSpacing="12" fill="#E8EDF2">
        <tspan fill="#8FA3B8">BAU</tspan><tspan fill="#00F2FF">KWELI</tspan>
      </text>
      <line x1="310" y1="500" x2="490" y2="500" stroke="#00F2FF" strokeWidth="0.5" opacity="0.25"/>
      <text x="400" y="522" textAnchor="middle" fontFamily="'JetBrains Mono', 'SF Mono', monospace" fontWeight="400" fontSize="18" letterSpacing="5" fill="#5A7A94" opacity="0.8">
        ENGINEERING CERTAINTY FROM FIELD DATA
      </text>
    </svg>
  );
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
        <div className="flex flex-col items-center mb-8">
          <BaukweliLogo width={280} />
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
