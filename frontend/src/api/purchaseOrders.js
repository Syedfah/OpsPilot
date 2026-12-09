import { apiRequest } from './client'

const base = '/api/v1/purchase-orders'

export const purchaseOrderApi = {
  list: (skip = 0, limit = 100) =>
    apiRequest(`${base}/?skip=${skip}&limit=${limit}`),

  get: id =>
    apiRequest(`${base}/${id}`),

  create: data =>
    apiRequest(`${base}/`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  update: (id, data) =>
    apiRequest(`${base}/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  cancel: id =>
    apiRequest(`${base}/${id}`, {
      method: 'DELETE',
    }),
}

export async function loadPurchaseOrders() {
  const records = new Map()

  for (let page = 0; page < 10; page++) {
    const result = await purchaseOrderApi.list(page * 100, 100)

    if (!Array.isArray(result)) {
      throw new Error('Unexpected purchase order response.')
    }

    for (const order of result) {
      records.set(order.po_id, order)
    }

    if (result.length < 100) {
      return {
        records: [...records.values()],
        limited: false,
      }
    }
  }

  return {
    records: [...records.values()],
    limited: true,
  }
}