import { useCallback, useEffect, useState } from 'react'
import { api, money } from './api.js'
import Landing from './pages/Landing.jsx'
import Designer from './pages/Designer.jsx'
import Orders from './pages/Orders.jsx'
import Admin from './pages/Admin.jsx'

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

export default function App() {
  const route = useHashRoute()
  const [wallet, setWallet] = useState(null)
  const refreshWallet = useCallback(() => api.wallet().then(setWallet).catch(() => {}), [])
  useEffect(() => {
    refreshWallet()
  }, [refreshWallet, route])

  const page = route.split('/')[0]
  const nav = [
    ['design', 'Design a suit'],
    ['orders', 'My orders'],
    ['admin', 'Admin'],
  ]

  return (
    <div className={`app ${page === '' ? 'is-landing' : 'is-workspace'}`}>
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
            <strong>{money(wallet.credit_available)}</strong>
          </div>
        )}
      </header>
      <main>
        {page === '' && <Landing />}
        {page === 'design' && <Designer onCharge={refreshWallet} />}
        {page === 'orders' && <Orders />}
        {page === 'admin' && <Admin />}
      </main>
      <footer className="footer">
        Prototype for review. All data is sample data. AI previews are simulated.
      </footer>
    </div>
  )
}
