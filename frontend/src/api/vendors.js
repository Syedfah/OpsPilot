import { apiRequest } from './client'

const base = '/api/v1/vendors'

export const vendorApi = {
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

  deactivate: id =>
    apiRequest(`${base}/${id}`, {
      method: 'DELETE',
    }),
}

export async function loadVendors() {
  const pageSize = 100
  const maxPages = 10
  const records = new Map()

  for (let page = 0; page < maxPages; page++) {
    const result = await vendorApi.list(page * pageSize, pageSize)

    if (!Array.isArray(result)) {
      throw new Error('Unexpected vendor response format')
    }

    for (const vendor of result) {
      records.set(vendor.vendor_id, vendor)
    }

    if (result.length < pageSize) {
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