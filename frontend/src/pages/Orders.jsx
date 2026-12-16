import { useEffect, useState } from 'react'
import { api, money } from '../api.js'
import SuitPreview from '../components/SuitPreview.jsx'

export function OrderPreview({ order }) {
  const r = order.request
  return (
    <SuitPreview
      fabric={order.render.fabric}
      category={r.category}
      lapel={r.lapel}
      buttons={r.buttons}
      finishColor={order.render.finish_color}
      trousers={r.category === 'sport_jacket' ? order.render.trousers : null}
      photoUrl={order.photo_url}
      scene={order.variation}
    />
  )
}

const FITTING = { in_store: 'Atelier visit', home_visit: 'Home visit', measurements: 'Own measurements' }

export default function Orders() {
  const [orders, setOrders] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api.orders().then(setOrders).catch((e) => setError(e.message))
  }, [])

  return (
    <div className="page">
      <h2 className="step-title">My orders</h2>
      {error && <p className="error">{error}</p>}
      {orders?.length === 0 && (
        <div className="empty">
          <p>No orders yet.</p>
          <a className="btn primary" href="#/design">
            Design a suit
          </a>
        </div>
      )}
      <div className="order-list">
        {orders?.map((o) => (
          <article key={o.id} className="order-card">
            <OrderPreview order={o} />
            <div>
              <p className="eyebrow">{o.id}</p>
              <h3>
                {o.render.category_name} in {o.render.fabric.name}
              </h3>
              <p className="muted">
                {o.variation.setting} · {FITTING[o.fitting]}
              </p>
              <dl className="summary compact">
                <div>
                  <dt>Subtotal</dt>
                  <dd>{money(o.quote.subtotal_cents)}</dd>
                </div>
                <div className="credit">
                  <dt>AI credit</dt>
                  <dd>−{money(o.quote.ai_credit_cents)}</dd>
                </div>
                <div className="total">
                  <dt>Total</dt>
                  <dd>{money(o.quote.total_cents)}</dd>
                </div>
              </dl>
              <span className="status">{o.status}</span>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
