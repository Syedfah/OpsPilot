import { apiRequest } from './client'

const base = '/api/v1/rag'

function post(path, body) {
  return apiRequest(`${base}${path}`, {
    method: 'POST',
    ...(body !== undefined
      ? { body: JSON.stringify(body) }
      : {}),
  })
}

export const ragApi = {
  index: documentId =>
    post(`/documents/${documentId}/index`),

  search: ({ question, top_k, document_id }) =>
    post('/search', {
      question,
      top_k,
      document_id,
    }),

  ask: ({ question, top_k, document_id }) =>
    post('/ask', {
      question,
      top_k,
      document_id,
    }),

  recommendation: (invoiceId, options) =>
    post(`/invoices/${invoiceId}/recommendation`, options),
}