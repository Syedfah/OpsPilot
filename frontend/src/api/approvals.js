import { apiRequest } from './client'
import { workflowApi } from './workflows'

const base = '/api/v1/workflows/approval'

function authorization(token) {
  if (!token?.trim()) {
    throw new Error('Reviewer access token is required.')
  }

  return {
    headers: {
      Authorization: `Bearer ${token.trim()}`,
    },
    cache: 'no-store',
    signal: AbortSignal.timeout(120000),
  }
}

export const approvalApi = {
  getWorkflow: workflowApi.getWorkflow,
  getRequest: workflowApi.getApproval,
  getAudit: workflowApi.getAudit,

  submitDecision: (id, token, decision, comments) =>
    apiRequest(`${base}/${encodeURIComponent(id)}/decision`, {
      ...authorization(token),
      method: 'POST',
      body: JSON.stringify({
        decision,
        comments: comments.trim(),
      }),
    }),

  resume: (id, token) =>
    apiRequest(`${base}/${encodeURIComponent(id)}/resume`, {
      ...authorization(token),
      method: 'POST',
    }),
}