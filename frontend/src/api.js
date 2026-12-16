export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, { credentials: 'include', ...options })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join(', ') : body.detail
    throw new ApiError(detail || `Request failed (${res.status})`, res.status)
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
  auth: {
    register: (data) => request('/auth/register', json('POST', data)),
    login: (data) => request('/auth/login', json('POST', data)),
    logout: () => request('/auth/logout', { method: 'POST' }),
    me: () => request('/auth/me'),
  },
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

export const money = (cents) => {
  const amount = cents / 100
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: amount % 1 ? 2 : 0,
  }).format(amount)
}
