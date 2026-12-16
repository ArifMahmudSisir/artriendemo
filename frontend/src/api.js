async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, options)
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join(', ') : body.detail
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return body
}

const json = (method, data) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

function upload(path, file) {
  const form = new FormData()
  form.append('file', file)
  return request(path, { method: 'POST', body: form })
}

export const api = {
  catalog: () => request('/catalog'),
  wallet: () => request('/wallet'),
  uploadFabric: (file) => upload('/fabrics/upload', file),
  uploadPhoto: (file) => upload('/photos/upload', file),
  generate: (data) => request('/generations', json('POST', data)),
  quote: (generationId) => request(`/orders/quote?generation_id=${generationId}`, { method: 'POST' }),
  order: (data) => request('/orders', json('POST', data)),
  orders: () => request('/orders'),
  admin: {
    stats: () => request('/admin/stats'),
    fabrics: () => request('/admin/fabrics'),
    addFabric: (data) => request('/admin/fabrics', json('POST', data)),
    patchFabric: (id, data) => request(`/admin/fabrics/${id}`, json('PATCH', data)),
    deleteFabric: (id) => request(`/admin/fabrics/${id}`, { method: 'DELETE' }),
    options: () => request('/admin/options'),
    toggleOption: (group, id, enabled) =>
      request(`/admin/options/${group}/${id}?enabled=${enabled}`, { method: 'PATCH' }),
    prompts: () => request('/admin/prompts'),
    savePrompts: (prompts) => request('/admin/prompts', json('PUT', { prompts })),
    settings: () => request('/admin/settings'),
    patchSettings: (data) => request('/admin/settings', json('PATCH', data)),
  },
}

export const money = (n) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: n % 1 ? 2 : 0 }).format(n)
