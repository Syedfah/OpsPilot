import { useEffect, useRef, useState } from 'react'
import PageHeader from '../components/PageHeader'
import RecordDetails from '../components/RecordDetails'
import { formatDateTime } from '../utils/formatters'
import WorkflowExecution from '../components/WorkflowExecution'
import { workflowApi } from '../api/workflows'
import { documentApi } from '../api/documents'
import '../styles/workflows.css'

const activeStatuses = ['queued', 'running']

function positiveId(value) {
  const id = Number(value)
  return Number.isSafeInteger(id) && id > 0
}

function uuidValid(value) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)
}

export default function Workflows() {
  const [documentId, setDocumentId] = useState('')
  const [policyId, setPolicyId] = useState('1')
  const [mode, setMode] = useState('parallel')

  const [ownerToken, setOwnerToken] = useState('')
  const [reviewerToken, setReviewerToken] = useState('')

  const [taskId, setTaskId] = useState('')
  const [workflowId, setWorkflowId] = useState('')

  const [task, setTask] = useState(null)
  const [workflow, setWorkflow] = useState(null)
  const [busy, setBusy] = useState(false)
  const [polling, setPolling] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const pendingRequest = useRef(null)
  const submittedRequests = useRef(new Map())
  const actionLock = useRef(false)

  const trackedId = task?.task_id
  const trackedStatus = task?.status

  useEffect(() => {
    if (!polling || !trackedId || !ownerToken.trim()) return
    if (!activeStatuses.includes(trackedStatus)) return

    let active = true
    let inFlight = false
    let controller

    async function refresh() {
      if (inFlight) return

      inFlight = true
      controller = new AbortController()

      const timeout = setTimeout(() => controller.abort(), 15000)

      try {
        const result = await workflowApi.getTask(
          trackedId,
          ownerToken,
          controller.signal,
        )

        if (!active) return

        setTask(result)

        if (!activeStatuses.includes(result.status)) {
          setPolling(false)
          setNotice(`Background task status: ${result.status}. Load the persistent workflow separately.`)
        }
      } catch (err) {
        if (!active) return

        setError(`Polling stopped: ${err.message}`)
        setPolling(false)
      } finally {
        clearTimeout(timeout)
        inFlight = false
      }
    }

    const timer = setInterval(refresh, 3000)

    return () => {
      active = false
      clearInterval(timer)
      controller?.abort()
    }
  }, [polling, trackedId, trackedStatus, ownerToken])

  async function perform(action) {
    if (actionLock.current) return

    actionLock.current = true
    setBusy(true)
    setPolling(false)
    setError('')
    setNotice('')

    try {
      await action()
    } catch (err) {
      setError(
        err.status === 404
          ? 'Record not found or access is not permitted for this credential.'
          : err.message,
      )
    } finally {
      actionLock.current = false
      setBusy(false)
    }
  }

  function acceptTask(result) {
    setTask(result)
    setTaskId(result.task_id)
    setWorkflowId(result.workflow_id)
    setWorkflow(null)
    setPolling(activeStatuses.includes(result.status))
  }

  function clearSession() {
    submittedRequests.current.clear()
    setPolling(false)
    setOwnerToken('')
    setReviewerToken('')
    setTask(null)
    setWorkflow(null)
    setTaskId('')
    setWorkflowId('')
    setError('')
    setNotice('Session credentials and displayed records cleared.')
  }

  async function submit(event) {
    event.preventDefault()

    await perform(async () => {
      if (!positiveId(documentId) || !positiveId(policyId)) {
        throw new Error('Enter valid positive document IDs.')
      }

      if (!ownerToken.trim()) {
        throw new Error('Enter the task-owner access token.')
      }

      if (Number(documentId) === 2) {
        throw new Error('Document #2 is protected demonstration data. Use a new test invoice.')
      }

      if (Number(documentId) === Number(policyId)) {
        throw new Error('Invoice and policy documents must be different.')
      }

      const payload = {
        document_id: Number(documentId),
        policy_document_id: Number(policyId),
        execution_mode: mode,
      }

      const fingerprint = JSON.stringify(payload)

      const previousId = submittedRequests.current.get(fingerprint)

      if (previousId) {
        const existing = await workflowApi.getTask(
          previousId,
          ownerToken,
        )

        acceptTask(existing)
        setNotice('Existing task retrieved. No duplicate workflow submitted.')
        return
      }

      if (
        pendingRequest.current &&
        pendingRequest.current.fingerprint !== fingerprint
      ) {
        throw new Error('A previous submission is unresolved. Recover its task before starting a different request.')
      }

      const [invoice, policy] = await Promise.all([
        documentApi.get(payload.document_id),
        documentApi.get(payload.policy_document_id),
      ])

      if (invoice.document_type !== 'invoice') {
        throw new Error('Select an invoice document.')
      }

      if (invoice.invoice_id != null) {
        throw new Error('This document is already linked to a registered invoice.')
      }

      if (policy.document_type !== 'policy') {
        throw new Error('Select a policy document.')
      }

      if (!window.confirm(
        'Submit this invoice for AI processing? This may consume LLM API usage. It will not authorize payment.',
      )) return

      if (!pendingRequest.current) {
        pendingRequest.current = {
          fingerprint,
          id: crypto.randomUUID(),
        }
      }

      const requestId = pendingRequest.current.id

      setTaskId(requestId)
      setWorkflowId(`approval-${requestId}`)
      setTask(null)
      setWorkflow(null)

      const result = await workflowApi.submitTask(
        payload,
        ownerToken,
        requestId,
      )

      submittedRequests.current.set(fingerprint, result.task_id)
      pendingRequest.current = null
      acceptTask(result)

      setNotice('Task accepted. Background processing is monitored separately from human approval.')
    })
  }

  async function loadTask(event) {
    event?.preventDefault()

    await perform(async () => {
      const id = taskId.trim()

      if (!uuidValid(id)) {
        throw new Error('Enter a valid task UUID.')
      }

      setTask(null)
      setWorkflow(null)

      const result = await workflowApi.getTask(id, ownerToken)

      if (pendingRequest.current?.id === result.task_id) {
        submittedRequests.current.set(
          pendingRequest.current.fingerprint,
          result.task_id,
        )
        pendingRequest.current = null
      }

      acceptTask(result)
      setNotice('Background task retrieved successfully.')
    })
  }

  async function loadWorkflow(event) {
    event?.preventDefault()

    await perform(async () => {
      const id = workflowId.trim()

      if (!id) {
        throw new Error('Enter a workflow ID.')
      }

      setWorkflow(null)

      const result = await workflowApi.getWorkflow(id, reviewerToken)

      setWorkflow(result)
      setNotice('Latest persistent workflow retrieved successfully.')
    })
  }

  const displayedWorkflow = workflow || task?.result

  return (
    <>
      <PageHeader
        title="AI Workflows"
        description="Submit background tasks and inspect persistent LangGraph execution."
      >
        <button
          className="btn btn-outline-secondary"
          onClick={clearSession}
          disabled={busy}
        >
          <i className="bi bi-shield-lock me-2" />
          Clear session
        </button>
      </PageHeader>

      <div className="alert alert-light border">
        <i className="bi bi-info-circle me-2" />
        Advisory procurement automation. No payment execution or authorization.
      </div>

      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      {notice && <div className="alert alert-info" role="status">{notice}</div>}

      <div className="row g-4">
        <div className="col-xl-5">
          <section className="workflow-card">
            <h5>New background workflow</h5>

            <form onSubmit={submit}>
              <fieldset disabled={busy}>
                <label className="form-label mt-3" htmlFor="invoice-doc">
                  Invoice document ID
                </label>

                <input
                  id="invoice-doc"
                  className="form-control"
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={documentId}
                  onChange={event => setDocumentId(event.target.value)}
                />

                <label className="form-label mt-3" htmlFor="policy-doc">
                  Policy document ID
                </label>

                <input
                  id="policy-doc"
                  className="form-control"
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={policyId}
                  onChange={event => setPolicyId(event.target.value)}
                />

                <label className="form-label mt-3" htmlFor="execution-mode">
                  Execution mode
                </label>

                <select
                  id="execution-mode"
                  className="form-select"
                  value={mode}
                  onChange={event => setMode(event.target.value)}
                >
                  <option value="sequential">Sequential</option>
                  <option value="parallel">Parallel</option>
                </select>

                <label className="form-label mt-3" htmlFor="owner-token">
                  Task-owner access token
                </label>

                <input
                  id="owner-token"
                  className="form-control"
                  type="password"
                  autoComplete="off"
                  value={ownerToken}
                  onChange={event => {
                    setPolling(false)
                    setOwnerToken(event.target.value)
                    setTask(null)
                    setWorkflow(null)
                  }}
                />

                <small className="text-secondary d-block mt-2">
                  Use the authorized task owner's credential.
                  Demo submission uses the finance director.
                </small>

                <button className="btn btn-primary w-100 mt-4" type="submit">
                  <i className="bi bi-play-circle me-2" />
                  {busy ? 'Working...' : 'Start AI Workflow'}
                </button>
              </fieldset>
            </form>

            <small className="text-secondary d-block mt-3">
              Existing demonstration document #2 is protected.
              Submission may consume AI API usage.
            </small>
          </section>

          <section className="workflow-card">
            <h5>Background task lookup</h5>

            <form onSubmit={loadTask}>
              <label className="form-label mt-3" htmlFor="task-id">Task UUID</label>

              <input
                id="task-id"
                className="form-control"
                value={taskId}
                onChange={event => setTaskId(event.target.value)}
                disabled={busy}
                required
              />

              <button
                className="btn btn-outline-primary w-100 mt-3"
                disabled={busy}
              >
                Load task
              </button>
            </form>

            <div className="form-check mt-3">
              <input
                id="task-polling"
                className="form-check-input"
                type="checkbox"
                checked={polling}
                disabled={busy || !task || !activeStatuses.includes(task.status)}
                onChange={event => setPolling(event.target.checked)}
              />
              <label className="form-check-label" htmlFor="task-polling">
                Auto-refresh every 3 seconds
              </label>
            </div>
          </section>

          <section className="workflow-card">
            <h5>Persistent workflow lookup</h5>

            <form onSubmit={loadWorkflow}>
              <label className="form-label mt-3" htmlFor="workflow-id">
                Workflow ID
              </label>

              <input
                id="workflow-id"
                className="form-control"
                value={workflowId}
                onChange={event => setWorkflowId(event.target.value)}
                disabled={busy}
                required
              />

              <label className="form-label mt-3" htmlFor="reviewer-token">
                Authorized reviewer token
              </label>

              <input
                id="reviewer-token"
                className="form-control"
                type="password"
                autoComplete="off"
                value={reviewerToken}
                onChange={event => {
                  setReviewerToken(event.target.value)
                  setWorkflow(null)
                }}
                disabled={busy}
                required
              />

              <small className="text-secondary d-block mt-2">
                For the existing demo, use the procurement manager credential.
              </small>

              <button
                className="btn btn-outline-primary w-100 mt-3"
                disabled={busy}
              >
                Load latest workflow
              </button>
            </form>
          </section>

          <div className="small text-secondary">
            Credentials are held in component memory, not local storage.
            Workflow lookup is ID-based because no global listing API exists.
          </div>
        </div>

        <div className="col-xl-7">
          {task && (
            <section className="workflow-card">
              <div className="d-flex justify-content-between align-items-center mb-3">
                <h5 className="mb-0">Background task</h5>
                <span className="badge text-bg-secondary text-capitalize">
                  {task.status.replaceAll('_', ' ')}
                </span>
              </div>

              <RecordDetails fields={[
                ['Task ID', task.task_id],
                ['Requested by', task.requested_by],
                ['Attempts', task.attempts],
                ['Created', formatDateTime(task.created_at)],
                ['Last updated', formatDateTime(task.updated_at)],
                ['Worker result state', task.result?.status],
              ]} />

              {task.error && (
                <div className="alert alert-danger mt-3">{task.error}</div>
              )}

              {task.status === 'needs_reconciliation' && (
                <div className="alert alert-warning mt-3">
                  This task requires reconciliation. Do not blindly resubmit it.
                </div>
              )}

              <p className="small text-secondary mt-3 mb-0">
                A completed background task does not necessarily mean
                the human approval workflow has finished.
              </p>
            </section>
          )}

          {displayedWorkflow ? (
            <WorkflowExecution
              workflow={displayedWorkflow}
              snapshot={!workflow}
            />
          ) : (
            <section className="workflow-card workflow-empty">
              <i className="bi bi-diagram-3" />
              <h5>No workflow loaded</h5>
              <p className="text-secondary mb-0">
                Retrieve an existing task or persistent workflow to inspect
                execution stages, metrics and results.
              </p>
            </section>
          )}
        </div>
      </div>
    </>
  )
}
