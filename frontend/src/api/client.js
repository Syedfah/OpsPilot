export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {})

  headers.set('Accept', 'application/json')

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(path, {
    ...options,
    headers,
  })

  const contentType = response.headers.get('content-type') || ''

  const data = response.status === 204
    ? null
    : contentType.includes('application/json')
      ? await response.json()
      : await response.text()

  if (!response.ok) {
    const detail = data?.detail

    const message = typeof detail === 'string'
      ? detail
      : Array.isArray(detail)
        ? detail.map(item => item.msg).join('; ')
        : `Request failed (${response.status})`

    const error = new Error(message)
    error.status = response.status
    throw error
  }

  return data
}

export const api = {
  health: () => apiRequest('/health'),
  vendors: () => apiRequest('/api/v1/vendors/'),
  purchaseOrders: () => apiRequest('/api/v1/purchase-orders/'),
  invoices: () => apiRequest('/api/v1/invoices/'),
}