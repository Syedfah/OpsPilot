import { apiRequest } from './client'

const base = '/api/v1/documents'

export const documentApi = {
  upload: (file, documentType) => {
    const form = new FormData()

    form.append('file', file)
    form.append('document_type', documentType)

    return apiRequest(`${base}/upload`, {
      method: 'POST',
      body: form,
    })
  },

  get: id =>
    apiRequest(`${base}/${id}`),

  process: id =>
    apiRequest(`${base}/${id}/process`, {
      method: 'POST',
    }),

  extractions: (id, skip = 0, limit = 100) =>
    apiRequest(`${base}/${id}/extractions?skip=${skip}&limit=${limit}`),

  getExtraction: id =>
    apiRequest(`${base}/extractions/${id}`),

  extractInvoice: id =>
    apiRequest(`${base}/${id}/extract-invoice`, {
      method: 'POST',
    }),

  validateExtraction: id =>
    apiRequest(`${base}/extractions/${id}/validate`, {
      method: 'POST',
    }),

  registerInvoice: id =>
    apiRequest(`${base}/extractions/${id}/register`, {
      method: 'POST',
    }),
}