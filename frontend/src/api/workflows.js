import { apiRequest } from './client'

const tasks = '/api/v1/tasks'
const workflows = '/api/v1/workflows/approval'

function authorized(token, signal) {
  if (!token?.trim()) {
    throw new Error('An access token is required.')
  }

  return {
    headers: {
      Authorization: `Bearer ${token.trim()}`,
    },
    signal,
    cache: 'no-store',
  }
}

export const workflowApi = {
  submitTask: (payload, token, requestId) => {
    const options = authorized(token, AbortSignal.timeout(30000))

    return apiRequest(`${tasks}/approval`, {
      ...options,
      method: 'POST',
      headers: {
        ...options.headers,
        'Idempotency-Key': requestId,
      },
      body: JSON.stringify(payload),
    })
  },

  getTask: (id, token, signal) =>
    apiRequest(
      `${tasks}/${encodeURIComponent(id)}`,
      authorized(token, signal || AbortSignal.timeout(15000)),
    ),

  getWorkflow: (id, token, signal) =>
    apiRequest(
      `${workflows}/${encodeURIComponent(id)}`,
      authorized(token, signal || AbortSignal.timeout(15000)),
    ),

  getApproval: (id, token) =>
    apiRequest(
      `${workflows}/${encodeURIComponent(id)}/request`,
      authorized(token, AbortSignal.timeout(15000)),
    ),

  getAudit: (id, token) =>
    apiRequest(
      `${workflows}/${encodeURIComponent(id)}/audit`,
      authorized(token, AbortSignal.timeout(15000)),
    ),
}
