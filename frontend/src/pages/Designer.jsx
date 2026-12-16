import { useEffect, useMemo, useRef, useState } from 'react'
import { api, money } from '../api.js'
import SuitPreview from '../components/SuitPreview.jsx'
import { Swatch, PINKED_CSS } from '../components/Fabric.jsx'
import { useAuth } from '../auth.jsx'
import { go } from '../App.jsx'

const PROGRESS_KEY = 'atelier.design'

const STEPS = ['Garment', 'Fabric', 'Details', 'Photo', 'Preview', 'Order']
const PATTERN_LABELS = {
  all: 'All cloths',
  solid: 'Plain',
  pinstripe: 'Pinstripe',
  chalkstripe: 'Chalkstripe',
  glencheck: 'Glen check',
  herringbone: 'Herringbone',
  windowpane: 'Windowpane',
  birdseye: "Bird's eye",
}
const LOADING_LINES = [
  'Reading your selections',
  'Building the image prompt',
  'Draping the cloth',
  'Rendering four variations',
]

export default function Designer({ onCharge }) {
  const { user } = useAuth()
  const [catalog, setCatalog] = useState(null)
  const [error, setError] = useState('')
  const [step, setStep] = useState(0)
  const [design, setDesign] = useState({
    category: null,
    fabric: null,
    lapel: 'notch',
    buttons: 'sb2',
    finish: 'horn',
    trousers: 'jeans_indigo',
  })
  const [photo, setPhoto] = useState(null)
  const [generation, setGeneration] = useState(null)
  const [picked, setPicked] = useState(0)
  const [order, setOrder] = useState(null)

  useEffect(() => {
    api.catalog().then((c) => {
      setCatalog(c)
      // Don't clobber a selection already restored from a saved in-progress design.
      setDesign((d) => (d.fabric ? d : {
        ...d,
        fabric: c.fabrics[0],
        lapel: c.options.lapel[0].id,
        buttons: c.options.buttons.find((b) => b.id === 'sb2')?.id ?? c.options.buttons[0].id,
        finish: c.options.button_finish[0].id,
        trousers: c.options.trousers[0].id,
      }))
    }).catch((e) => setError(e.message))
  }, [])

  // Restore progress that was serialized before a login redirect, now that we're signed in.
  useEffect(() => {
    if (!user) return
    const raw = sessionStorage.getItem(PROGRESS_KEY)
    if (!raw) return
    sessionStorage.removeItem(PROGRESS_KEY)
    try {
      const saved = JSON.parse(raw)
      if (saved.design) setDesign(saved.design)
      if (typeof saved.step === 'number') setStep(saved.step)
      if (saved.photo !== undefined) setPhoto(saved.photo)
      if (saved.generation !== undefined) setGeneration(saved.generation)
      if (typeof saved.picked === 'number') setPicked(saved.picked)
    } catch {
      // Corrupt or unparsable: ignore and continue with a fresh design.
    }
  }, [user])

  const set = (patch) => setDesign((d) => ({ ...d, ...patch }))

  // Returns true if signed in. Otherwise saves progress and sends the customer to log in.
  const guard = () => {
    if (user) return true
    sessionStorage.setItem(PROGRESS_KEY, JSON.stringify({ step, design, photo, generation, picked }))
    go('login?next=design')
    return false
  }

  if (error && !catalog) return <div className="page"><p className="error">{error}</p></div>
  if (!catalog) return <div className="page"><p className="muted">Loading the collection…</p></div>

  const opt = (group, id) => catalog.options[group].find((o) => o.id === id)
  const previewProps = {
    fabric: design.fabric,
    category: design.category ?? 'two_piece',
    lapel: design.lapel,
    buttons: design.buttons,
    finishColor: opt('button_finish', design.finish)?.color,
    trousers: design.category === 'sport_jacket' ? opt('trousers', design.trousers) : null,
    photoUrl: photo?.url,
  }

  const canNext = [Boolean(design.category), Boolean(design.fabric), true, true, Boolean(generation), false][step]

  return (
    <div className="page designer">
      <ol className="stepper">
        {STEPS.map((s, i) => (
          <li key={s} className={i === step ? 'current' : i < step ? 'done' : ''}>
            <button disabled={i > step || order} onClick={() => setStep(i)}>
              <span>{i + 1}</span>
              {s}
            </button>
          </li>
        ))}
      </ol>

      {step === 0 && (
        <CategoryStep catalog={catalog} design={design} set={set} />
      )}

      {step >= 1 && step <= 3 && (
        <div className="split">
          <div className="panel">
            {step === 1 && <FabricStep catalog={catalog} design={design} set={set} guard={guard} />}
            {step === 2 && <DetailsStep catalog={catalog} design={design} set={set} />}
            {step === 3 && <PhotoStep photo={photo} setPhoto={setPhoto} guard={guard} />}
          </div>
          <aside className="live">
            <SuitPreview {...previewProps} />
            <Summary catalog={catalog} design={design} />
          </aside>
        </div>
      )}

      {step === 4 && (
        <PreviewStep
          catalog={catalog}
          design={design}
          photo={photo}
          previewProps={previewProps}
          generation={generation}
          setGeneration={(g) => {
            setGeneration(g)
            setPicked(0)
            onCharge()
          }}
          picked={picked}
          setPicked={setPicked}
          guard={guard}
        />
      )}

      {step === 5 && (
        <OrderStep
          generation={generation}
          picked={picked}
          previewProps={previewProps}
          order={order}
          guard={guard}
          setOrder={(o) => {
            setOrder(o)
            onCharge()
          }}
        />
      )}

      {step < 5 && (
        <div className="step-nav">
          <button className="btn ghost" disabled={step === 0} onClick={() => setStep(step - 1)}>
            Back
          </button>
          <button className="btn primary" disabled={!canNext} onClick={() => setStep(step + 1)}>
            {step === 3 ? (photo ? 'Continue to AI preview' : 'Skip photo, continue') : step === 4 ? 'Order this design' : 'Continue'}
          </button>
        </div>
      )}
    </div>
  )
}

function CategoryStep({ catalog, design, set }) {
  const sample = catalog.fabrics[0]
  return (
    <div>
      <h2 className="step-title">What are we making?</h2>
      <div className="category-grid">
        {catalog.categories.map((c) => (
          <button
            key={c.id}
            className={`category-card ${design.category === c.id ? 'selected' : ''}`}
            onClick={() => set({ category: c.id })}
          >
            <SuitPreview
              fabric={design.fabric ?? sample}
              category={c.id}
              trousers={c.id === 'sport_jacket' ? catalog.options.trousers[0] : null}
            />
            <div className="category-meta">
              <h3>{c.name}</h3>
              <p>{c.tagline}</p>
              <span className="price">From {money(c.base_price_cents)}</span>
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}

function FabricStep({ catalog, design, set, guard }) {
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [custom, setCustom] = useState(design.fabric?.custom ? design.fabric : null)
  const input = useRef(null)
  const patterns = useMemo(() => ['all', ...new Set(catalog.fabrics.map((f) => f.pattern))], [catalog])
  const [filter, setFilter] = useState('all')
  const list = catalog.fabrics.filter((f) => filter === 'all' || f.pattern === filter)

  const onFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!guard()) {
      e.target.value = ''
      return
    }
    setUploading(true)
    setError('')
    try {
      const f = await api.uploadFabric(file)
      setCustom(f)
      set({ fabric: f })
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  return (
    <div>
      <h2 className="step-title">Choose the cloth</h2>
      <div className="chips">
        {patterns.map((p) => (
          <button key={p} className={`chip ${filter === p ? 'on' : ''}`} onClick={() => setFilter(p)}>
            {PATTERN_LABELS[p] ?? p}
          </button>
        ))}
      </div>
      <div className="fabric-grid">
        {list.map((f) => (
          <button
            key={f.id}
            className={`fabric-card ${design.fabric?.id === f.id ? 'selected' : ''}`}
            onClick={() => set({ fabric: f })}
          >
            <Swatch fabric={f} size={72} />
            <div>
              <strong>{f.name}</strong>
              <span>{f.mill}</span>
              <span>
                {f.composition}, {f.weight}
              </span>
              <em>{f.premium_cents ? `+${money(f.premium_cents)}` : 'Included'}</em>
            </div>
          </button>
        ))}
        {custom && (
          <button
            className={`fabric-card ${design.fabric?.id === custom.id ? 'selected' : ''}`}
            onClick={() => set({ fabric: custom })}
          >
            <img src={custom.image_url} alt="" className="custom-swatch" style={{ clipPath: PINKED_CSS }} />
            <div>
              <strong>Your fabric</strong>
              <span>Uploaded image</span>
              <em>Priced at fitting</em>
            </div>
          </button>
        )}
        <button className="fabric-card upload" onClick={() => input.current?.click()} disabled={uploading}>
          <div className="upload-icon">+</div>
          <div>
            <strong>{uploading ? 'Uploading…' : 'Upload your own fabric'}</strong>
            <span>A flat, well-lit photo of the cloth, JPG, PNG or WEBP</span>
          </div>
        </button>
        <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={onFile} />
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  )
}

function OptionGroup({ title, items, value, onChange, swatch }) {
  return (
    <fieldset className="option-group">
      <legend>{title}</legend>
      <div className="options">
        {items.map((o) => (
          <button key={o.id} className={`option ${value === o.id ? 'selected' : ''}`} onClick={() => onChange(o.id)}>
            {swatch && <i className="dot" style={{ background: o.color }} />}
            <span>
              <strong>{o.name}</strong>
              {o.note && <small>{o.note}</small>}
            </span>
          </button>
        ))}
      </div>
    </fieldset>
  )
}

function DetailsStep({ catalog, design, set }) {
  const o = catalog.options
  return (
    <div>
      <h2 className="step-title">Shape the details</h2>
      <OptionGroup title="Lapel" items={o.lapel} value={design.lapel} onChange={(lapel) => set({ lapel })} />
      <OptionGroup title="Fastening" items={o.buttons} value={design.buttons} onChange={(buttons) => set({ buttons })} />
      <OptionGroup title="Buttons" items={o.button_finish} value={design.finish} onChange={(finish) => set({ finish })} swatch />
      {design.category === 'sport_jacket' && (
        <OptionGroup
          title="Wear it with"
          items={o.trousers}
          value={design.trousers}
          onChange={(trousers) => set({ trousers })}
          swatch
        />
      )}
    </div>
  )
}

function PhotoStep({ photo, setPhoto, guard }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const input = useRef(null)
  const onFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!guard()) {
      e.target.value = ''
      return
    }
    setBusy(true)
    setError('')
    try {
      setPhoto(await api.uploadPhoto(file))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
      e.target.value = ''
    }
  }
  return (
    <div>
      <h2 className="step-title">Add your photo</h2>
      <p className="muted">
        A full-length or upper-body photo, facing the camera. The AI keeps your face and proportions and dresses you in
        the design.
      </p>
      <button className="dropzone" onClick={() => input.current?.click()} disabled={busy}>
        {photo ? (
          <img src={photo.url} alt="Your uploaded photo" />
        ) : (
          <span>{busy ? 'Uploading…' : 'Click to upload a photo'}</span>
        )}
      </button>
      {photo && (
        <button className="btn link" onClick={() => setPhoto(null)}>
          Remove photo
        </button>
      )}
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={onFile} />
      {error && <p className="error">{error}</p>}
      <ul className="tips">
        <li>Stand straight, arms relaxed</li>
        <li>Plain background and even light work best</li>
        <li>Your photo is used only to generate your previews</li>
      </ul>
    </div>
  )
}

function Summary({ catalog, design }) {
  const cat = catalog.categories.find((c) => c.id === design.category)
  const name = (g, id) => catalog.options[g].find((o) => o.id === id)?.name
  const rows = [
    ['Garment', cat?.name],
    ['Cloth', design.fabric?.name],
    ['Lapel', name('lapel', design.lapel)],
    ['Fastening', name('buttons', design.buttons)],
    ['Buttons', name('button_finish', design.finish)],
  ]
  if (design.category === 'sport_jacket') rows.push(['With', name('trousers', design.trousers)])
  const total = (cat?.base_price_cents ?? 0) + (design.fabric?.premium_cents ?? 0)
  return (
    <dl className="summary">
      {rows.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
      <div className="total">
        <dt>Estimate</dt>
        <dd>{money(total)}</dd>
      </div>
    </dl>
  )
}

function PreviewStep({ catalog, design, photo, previewProps, generation, setGeneration, picked, setPicked, guard }) {
  const [busy, setBusy] = useState(false)
  const [line, setLine] = useState(0)
  const [error, setError] = useState('')
  const [showPrompt, setShowPrompt] = useState(false)

  useEffect(() => {
    if (!busy) return
    setLine(0)
    const t = setInterval(() => setLine((l) => Math.min(l + 1, LOADING_LINES.length - 1)), 450)
    return () => clearInterval(t)
  }, [busy])

  const run = async () => {
    if (!guard()) return
    setBusy(true)
    setError('')
    try {
      const g = await api.generate({
        category: design.category,
        fabric_id: design.fabric.id,
        lapel: design.lapel,
        buttons: design.buttons,
        button_finish: design.finish,
        trousers: design.category === 'sport_jacket' ? design.trousers : null,
        photo_id: photo?.id ?? null,
      })
      setGeneration(g)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const price = money(catalog.generation_price_cents)

  if (busy) {
    return (
      <div className="generating">
        <div className="loom" />
        <p>{LOADING_LINES[line]}…</p>
      </div>
    )
  }

  if (!generation) {
    return (
      <div className="split">
        <div className="panel">
          <h2 className="step-title">Ready for your AI preview</h2>
          <p className="muted">
            We turn your selections into a tuned prompt automatically. You get {catalog.variations_per_generation}{' '}
            variations in different settings.
          </p>
          <div className="charge-box">
            <div>
              <strong>{price} per generation</strong>
              <span>Credited back in full when you place an order.</span>
            </div>
            <button className="btn primary" onClick={run}>
              Generate previews · {price}
            </button>
          </div>
          {!photo && <p className="note">No photo added, so previews use our house model</p>}
          {error && <p className="error">{error}</p>}
        </div>
        <aside className="live">
          <SuitPreview {...previewProps} />
          <Summary catalog={catalog} design={design} />
        </aside>
      </div>
    )
  }

  return (
    <div>
      <div className="results-head">
        <div>
          <h2 className="step-title">Your previews</h2>
          <p className="muted">Pick the one you like best. Simulated output; production uses {generation.model}</p>
        </div>
        <button className="btn ghost" onClick={run}>
          Generate again · {price}
        </button>
      </div>
      <div className="results">
        {generation.variations.map((v) => (
          <button
            key={v.index}
            className={`result ${picked === v.index ? 'selected' : ''}`}
            onClick={() => setPicked(v.index)}
          >
            <SuitPreview {...previewProps} photoUrl={generation.photo_url} scene={v} />
            <span>{v.setting}</span>
          </button>
        ))}
      </div>
      <button className="btn link" onClick={() => setShowPrompt(!showPrompt)}>
        {showPrompt ? 'Hide' : 'Show'} the prompt sent to the image model
      </button>
      {showPrompt && <pre className="prompt">{generation.variations[picked].prompt}</pre>}
    </div>
  )
}

function OrderStep({ generation, picked, previewProps, order, setOrder, guard }) {
  const { user } = useAuth()
  const [quote, setQuote] = useState(null)
  const [fitting, setFitting] = useState('in_store')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const variation = generation.variations[picked]

  useEffect(() => {
    if (order) return
    if (!guard()) return
    api.quote(generation.id).then(setQuote).catch((e) => setError(e.message))
  }, [generation.id, order])

  const submit = async (e) => {
    e.preventDefault()
    if (!guard()) return
    setBusy(true)
    setError('')
    try {
      setOrder(await api.order({ generation_id: generation.id, variation_index: picked, fitting }))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  if (order) {
    return (
      <div className="confirm">
        <SuitPreview {...previewProps} photoUrl={order.photo_url} scene={order.variation} />
        <div>
          <p className="eyebrow">Order {order.id}</p>
          <h2>Thank you, {order.customer.name.split(' ')[0]}</h2>
          <p className="muted">
            Your tailor will contact you at {order.customer.email} to book your fitting. Your AI preview credit of{' '}
            {money(order.quote.ai_credit_cents)} was credited to this order.
          </p>
          <div className="hero-actions">
            <a className="btn primary" href="#/orders">
              View my orders
            </a>
            <a className="btn ghost" href="#/" onClick={() => setTimeout(() => window.location.reload(), 0)}>
              Design another
            </a>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="split">
      <form className="panel" onSubmit={submit}>
        <h2 className="step-title">Place your order</h2>
        <label>
          Full name
          <p className="readonly">{user?.name}</p>
        </label>
        <label>
          Email
          <p className="readonly">{user?.email}</p>
        </label>
        <label>
          Fitting
          <select value={fitting} onChange={(e) => setFitting(e.target.value)}>
            <option value="in_store">Visit the atelier</option>
            <option value="home_visit">Tailor home visit</option>
            <option value="measurements">Send my own measurements</option>
          </select>
        </label>
        {quote && (
          <dl className="summary quote">
            <div>
              <dt>Garment</dt>
              <dd>{money(quote.base_cents)}</dd>
            </div>
            <div>
              <dt>Cloth premium</dt>
              <dd>{money(quote.fabric_premium_cents)}</dd>
            </div>
            <div className="credit">
              <dt>AI preview credit</dt>
              <dd>−{money(quote.ai_credit_cents)}</dd>
            </div>
            <div className="total">
              <dt>Total</dt>
              <dd>{money(quote.total_cents)}</dd>
            </div>
          </dl>
        )}
        {error && <p className="error">{error}</p>}
        <button className="btn primary wide" disabled={busy || !quote}>
          {busy ? 'Placing order…' : 'Confirm order'}
        </button>
        <p className="note">No payment is taken in this prototype</p>
      </form>
      <aside className="live">
        <SuitPreview {...previewProps} photoUrl={generation.photo_url} scene={variation} />
        <p className="caption">{variation.setting}</p>
      </aside>
    </div>
  )
}
