import { apiRequest } from './client'

const base = '/api/v1/invoices'
const validation = '/api/v1/validation/invoices'

export const invoiceApi = {
  list: (skip = 0, limit = 100) =>
    apiRequest(`${base}/?skip=${skip}&limit=${limit}`),

  get: id =>
    apiRequest(`${base}/${id}`),

  history: (id, skip = 0, limit = 100) =>
    apiRequest(`${validation}/${id}/history?skip=${skip}&limit=${limit}`),

  validate: id =>
    apiRequest(`${validation}/${id}`, {
      method: 'POST',
    }),
}

export async function loadInvoices() {
  const records = new Map()

  for (let page = 0; page < 10; page++) {
    const result = await invoiceApi.list(page * 100, 100)

    if (!Array.isArray(result)) {
      throw new Error('Unexpected invoice response.')
    }

    for (const invoice of result) {
      records.set(invoice.invoice_id, invoice)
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