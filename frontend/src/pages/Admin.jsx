import { useEffect, useState } from 'react'
import { api, money } from '../api.js'
import { Swatch } from '../components/Fabric.jsx'
import { useAuth } from '../auth.jsx'

const TABS = ['Overview', 'Fabrics', 'Options', 'AI prompts & pricing']
const CAT_NAMES = { sport_jacket: 'Sport Jacket', two_piece: 'Two-Piece Suit', three_piece: 'Three-Piece Suit' }

export default function Admin() {
  const { user } = useAuth()
  const [tab, setTab] = useState(0)

  if (!user.is_admin) {
    return (
      <div className="page admin">
        <h2 className="step-title">Admin</h2>
        <p className="error">Admin only</p>
      </div>
    )
  }

  return (
    <div className="page admin">
      <div className="admin-head">
        <h2 className="step-title">Admin</h2>
        <div className="tabs">
          {TABS.map((t, i) => (
            <button key={t} className={tab === i ? 'on' : ''} onClick={() => setTab(i)}>
              {t}
            </button>
          ))}
        </div>
      </div>
      {tab === 0 && <Overview />}
      {tab === 1 && <Fabrics />}
      {tab === 2 && <Options />}
      {tab === 3 && <Prompts />}
    </div>
  )
}

function Overview() {
  const [s, setS] = useState(null)
  useEffect(() => {
    api.admin.stats().then(setS)
  }, [])
  if (!s) return <p className="muted">Loading…</p>
  const tiles = [
    ['AI generations', s.generations],
    ['AI revenue', money(s.ai_revenue_cents)],
    ['Credited back', money(s.ai_credited_cents)],
    ['Orders', s.orders],
    ['Order revenue', money(s.order_revenue_cents)],
    ['Preview to order', `${s.conversion}%`],
  ]
  return (
    <div>
      <div className="tiles">
        {tiles.map(([k, v]) => (
          <div key={k} className="tile">
            <span>{k}</span>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <h3 className="section-title">Recent generations</h3>
      {s.recent_generations.length === 0 ? (
        <p className="muted">None yet. Run a preview from the designer and it appears here.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Garment</th>
              <th>Charge</th>
              <th>Status</th>
              <th>Prompt (variation 1)</th>
            </tr>
          </thead>
          <tbody>
            {s.recent_generations.map((g) => (
              <tr key={g.id}>
                <td className="mono">{g.id}</td>
                <td>{CAT_NAMES[g.category]}</td>
                <td>{money(g.charge_cents)}</td>
                <td>{g.credited ? <span className="badge ok">Credited</span> : <span className="badge">Charged</span>}</td>
                <td className="prompt-cell">{g.prompt}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <h3 className="section-title">Orders</h3>
      {s.orders_list.length === 0 ? (
        <p className="muted">No orders yet.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Order</th>
              <th>Customer</th>
              <th>Garment</th>
              <th>Total</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {s.orders_list.map((o) => (
              <tr key={o.id}>
                <td className="mono">{o.id}</td>
                <td>{o.customer.name}</td>
                <td>
                  {o.render.category_name}, {o.render.fabric.name}
                </td>
                <td>{money(o.quote.total_cents)}</td>
                <td>{o.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

const EMPTY = { name: '', mill: '', composition: 'Super 120s wool', weight: '260 g', color: '#3b4a5e', pattern: 'solid', premium: 0 }
const PATTERNS = ['solid', 'pinstripe', 'chalkstripe', 'glencheck', 'herringbone', 'windowpane', 'birdseye']

function Fabrics() {
  const [list, setList] = useState([])
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState('')
  const load = () => api.admin.fabrics().then(setList)
  useEffect(() => {
    load()
  }, [])

  const add = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const { premium, ...rest } = form
      await api.admin.addFabric({
        ...rest,
        premium_cents: Math.round(Number(premium) * 100),
        mill: form.mill || 'House',
      })
      setForm(EMPTY)
      load()
    } catch (err) {
      setError(err.message)
    }
  }
  const field = (k) => ({ value: form[k], onChange: (e) => setForm({ ...form, [k]: e.target.value }) })

  return (
    <div className="admin-fabrics">
      <form className="panel add-fabric" onSubmit={add}>
        <h3>Add a cloth</h3>
        <div className="add-preview">
          <Swatch fabric={{ id: 'new', ...form }} size={96} />
        </div>
        <label>
          Name
          <input required {...field('name')} placeholder="e.g. Slate Flannel" />
        </label>
        <label>
          Mill
          <input {...field('mill')} placeholder="House" />
        </label>
        <div className="row">
          <label>
            Colour
            <input type="color" {...field('color')} />
          </label>
          <label>
            Pattern
            <select {...field('pattern')}>
              {PATTERNS.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </label>
        </div>
        <div className="row">
          <label>
            Composition
            <input {...field('composition')} />
          </label>
          <label>
            Premium ($)
            <input type="number" min="0" {...field('premium')} />
          </label>
        </div>
        {error && <p className="error">{error}</p>}
        <button className="btn primary wide">Add to collection</button>
      </form>
      <table className="table">
        <thead>
          <tr>
            <th />
            <th>Cloth</th>
            <th>Pattern</th>
            <th>Premium</th>
            <th>Visible</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {list.map((f) => (
            <tr key={f.id} className={f.available ? '' : 'dim'}>
              <td>
                <Swatch fabric={f} size={36} />
              </td>
              <td>
                <strong>{f.name}</strong>
                <div className="muted small">{f.mill}</div>
              </td>
              <td>{f.pattern}</td>
              <td>{f.premium_cents ? money(f.premium_cents) : '—'}</td>
              <td>
                <Toggle
                  on={f.available}
                  onChange={(v) => {
                    setError('')
                    api.admin.patchFabric(f.id, { available: v }).then(load).catch((err) => setError(err.message))
                  }}
                />
              </td>
              <td>
                <button
                  className="btn link danger"
                  onClick={() => {
                    setError('')
                    api.admin.deleteFabric(f.id).then(load).catch((err) => setError(err.message))
                  }}
                >
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Toggle({ on, onChange }) {
  return (
    <button type="button" className={`toggle ${on ? 'on' : ''}`} onClick={() => onChange(!on)} aria-pressed={on}>
      <span />
    </button>
  )
}

const GROUPS = { lapel: 'Lapels', buttons: 'Fastenings', button_finish: 'Button finishes', trousers: 'Sport jacket pairings' }

function Options() {
  const [opts, setOpts] = useState(null)
  const [error, setError] = useState('')
  const load = () => api.admin.options().then(setOpts)
  useEffect(() => {
    load()
  }, [])
  const toggle = async (g, id, v) => {
    setError('')
    try {
      await api.admin.toggleOption(g, id, v)
      load()
    } catch (e) {
      setError(e.message)
    }
  }
  if (!opts) return <p className="muted">Loading…</p>
  return (
    <div>
      <p className="muted">Turn options off to hide them from customers. Changes apply on the next visit to the designer.</p>
      {error && <p className="error">{error}</p>}
      <div className="option-admin">
        {Object.entries(GROUPS).map(([g, title]) => (
          <div key={g} className="panel">
            <h3>{title}</h3>
            {opts[g].map((o) => (
              <div key={o.id} className="option-row">
                {o.color && <i className="dot" style={{ background: o.color }} />}
                <span>{o.name}</span>
                <Toggle on={o.enabled} onChange={(v) => toggle(g, o.id, v)} />
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

function Prompts() {
  const [data, setData] = useState(null)
  const [draft, setDraft] = useState({})
  const [settings, setSettings] = useState(null)
  const [priceDollars, setPriceDollars] = useState('0')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.admin.prompts().then((d) => {
      setData(d)
      setDraft(d.prompts)
    })
    api.admin.settings().then((s) => {
      setSettings(s)
      setPriceDollars(String(s.generation_price_cents / 100))
    })
  }, [])

  const save = async () => {
    setError('')
    setMsg('')
    try {
      await api.admin.savePrompts(draft)
      await api.admin.patchSettings({
        generation_price_cents: Math.round(Number(priceDollars) * 100),
        credit_on_purchase: settings.credit_on_purchase,
        variations_per_generation: Number(settings.variations_per_generation),
      })
      setMsg('Saved')
    } catch (e) {
      setError(e.message)
    }
  }

  if (!data || !settings) return <p className="muted">Loading…</p>
  return (
    <div className="prompts-admin">
      <div className="panel pricing">
        <h3>Generation pricing</h3>
        <label>
          Price per generation ($)
          <input
            type="number"
            step="0.5"
            min="0"
            value={priceDollars}
            onChange={(e) => setPriceDollars(e.target.value)}
          />
        </label>
        <label>
          Variations per generation
          <select
            value={settings.variations_per_generation}
            onChange={(e) => setSettings({ ...settings, variations_per_generation: e.target.value })}
          >
            {[1, 2, 3, 4].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={settings.credit_on_purchase}
            onChange={(e) => setSettings({ ...settings, credit_on_purchase: e.target.checked })}
          />
          Credit generation charges back on purchase
        </label>
        <div className="muted small">
          Provider: {settings.ai_provider} · model {settings.openai_model}
        </div>
      </div>
      <div className="panel">
        <h3>Prompt templates</h3>
        <p className="muted small">
          Customers never write prompts. These templates are filled from their selections. Placeholders:{' '}
          {data.placeholders.map((p) => (
            <code key={p}>{`{${p}}`}</code>
          ))}
        </p>
        {Object.entries(draft).map(([cat, text]) => (
          <label key={cat}>
            {CAT_NAMES[cat]}
            <textarea rows={5} value={text} onChange={(e) => setDraft({ ...draft, [cat]: e.target.value })} />
          </label>
        ))}
        {error && <p className="error">{error}</p>}
        {msg && <p className="ok">{msg}</p>}
        <button className="btn primary" onClick={save}>
          Save prompts and pricing
        </button>
      </div>
    </div>
  )
}
