import { useCallback, useEffect, useState } from 'react'
import { api, money } from './api.js'
import { AuthProvider, useAuth } from './auth.jsx'
import Landing from './pages/Landing.jsx'
import Designer from './pages/Designer.jsx'
import Orders from './pages/Orders.jsx'
import Admin from './pages/Admin.jsx'
import Login from './pages/Login.jsx'

function useHashRoute() {
  const get = () => window.location.hash.replace(/^#\/?/, '') || ''
  const [route, setRoute] = useState(get)
  useEffect(() => {
    const onChange = () => {
      setRoute(get())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}

export const go = (path) => {
  window.location.hash = `/${path}`
}

function RequireAuth({ route, children }) {
  const { user, loading } = useAuth()
  useEffect(() => {
    if (!loading && !user) go(`login?next=${route}`)
  }, [loading, user, route])
  if (loading) return <div className="page"><p className="muted">Loading…</p></div>
  if (!user) return null
  return children
}

function Header({ page, wallet }) {
  const { user, loading, logout } = useAuth()

  const nav = [
    ['design', 'Design a suit'],
    ['orders', 'My orders'],
    ['admin', 'Admin'],
  ]

  return (
    <header className="topbar">
      <a href="#/" className="brand">
        Atelier <span>AI</span>
      </a>
      <nav>
        {nav.map(([path, label]) => (
          <a key={path} href={`#/${path}`} className={page === path ? 'active' : ''}>
            {label}
          </a>
        ))}
      </nav>
      {wallet && (
        <div className="wallet" title="AI preview charges are credited back when you order">
          <span>Preview credit</span>
          <strong>{money(wallet.credit_available_cents)}</strong>
        </div>
      )}
      {!loading && (
        user ? (
          <div className="account">
            <span className="muted">{user.name}</span>
            <button type="button" className="btn link" onClick={() => logout().then(() => go(''))}>
              Sign out
            </button>
          </div>
        ) : (
          <a className="btn ghost" href="#/login">
            Log in
          </a>
        )
      )}
    </header>
  )
}

function Shell() {
  const { user } = useAuth()
  const route = useHashRoute()
  const [path, query] = route.split('?')
  const page = path.split('/')[0]
  const params = new URLSearchParams(query)

  const [wallet, setWallet] = useState(null)
  const refreshWallet = useCallback(() => {
    api.wallet().then(setWallet).catch(() => setWallet(null))
  }, [])
  useEffect(() => {
    if (!user) {
      setWallet(null)
      return
    }
    refreshWallet()
  }, [user, page, refreshWallet])

  return (
    <div className={`app ${page === '' ? 'is-landing' : 'is-workspace'}`}>
      <Header page={page} wallet={wallet} />
      <main>
        {page === '' && <Landing />}
        {page === 'design' && <Designer onCharge={refreshWallet} />}
        {page === 'orders' && (
          <RequireAuth route="orders">
            <Orders />
          </RequireAuth>
        )}
        {page === 'admin' && (
          <RequireAuth route="admin">
            <Admin />
          </RequireAuth>
        )}
        {page === 'login' && <Login next={params.get('next')} />}
      </main>
      <footer className="footer">
        AI previews are simulated.
      </footer>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  )
}
