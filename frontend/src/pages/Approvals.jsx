import FormattedAnswer from '../components/FormattedAnswer'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import RecordDetails from '../components/RecordDetails'
import { formatDateTime, formatMoney } from '../utils/formatters'
import { approvalApi } from '../api/approvals'
import '../styles/approvals.css'

const demoWorkflow =
  'approval-95b05327-1140-4e1b-bfd7-3e0af9051631'

function ApprovalStatus({ status }) {
  const colors = {
    approved: 'success',
    rejected: 'danger',
    pending: 'warning',
    completed: 'success',
    awaiting_approval: 'warning',
  }

  return (
    <span className={`badge text-bg-${colors[status] || 'secondary'}`}>
      {String(status || 'unknown').replaceAll('_', ' ')}
    </span>
  )
}

export default function Approvals() {
  const [workflowId, setWorkflowId] = useState('')
  const [token, setToken] = useState('')
  const [session, setSession] = useState(null)
  const [comments, setComments] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const approval = session?.approval
  const workflow = session?.workflow
  const report = workflow?.final_report
  const extracted = report?.extracted_data
  const validation = report?.validation
  const policy = report?.policy

  const protectedDemo =
    session?.id === demoWorkflow ||
    approval?.document_id === 2

  const waitingForHuman =
    workflow?.status === 'awaiting_approval' &&
    workflow?.next_nodes?.includes('human_approval')

  const canDecide =
    Boolean(session) &&
    !protectedDemo &&
    approval?.status === 'pending' &&
    waitingForHuman &&
    approval?.payment_authorized === false &&
    workflow?.payment_authorized === false

  const canResume =
    Boolean(session) &&
    !protectedDemo &&
    ['approved', 'rejected'].includes(approval?.status) &&
    waitingForHuman &&
    approval?.payment_authorized === false &&
    workflow?.payment_authorized === false

  function clearLoadedRecord() {
    setSession(null)
    setComments('')
    setError('')
    setNotice('')
  }

  async function fetchRecord(id, accessToken) {
    const [request, execution] = await Promise.all([
      approvalApi.getRequest(id, accessToken),
      approvalApi.getWorkflow(id, accessToken),
    ])

    if (
      request.workflow_id !== id ||
      execution.thread_id !== id ||
      request.approval_id !== execution.approval_id ||
      request.document_id !== execution.document_id
    ) {
      throw new Error('Workflow and approval identifiers do not match.')
    }

    return {
      id,
      approval: request,
      workflow: execution,
    }
  }

  async function loadApproval(event) {
    event.preventDefault()

    const id = workflowId.trim()
    const accessToken = token.trim()

    if (!id || !accessToken || busy) return

    clearLoadedRecord()
    setBusy('Loading approval')

    try {
      const record = await fetchRecord(id, accessToken)
      setSession(record)
      setNotice('Approval request retrieved successfully.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  async function submitDecision(decision) {
    if (!canDecide || busy) return

    const reviewComments = comments.trim()

    if (!reviewComments || reviewComments.length > 2000) {
      setError('Enter reviewer comments between 1 and 2000 characters.')
      return
    }

    const confirmed = window.confirm(
      `Submit ${decision} decision for approval #${approval.approval_id}? ` +
      'This records a reviewer decision, not payment authorization.'
    )

    if (!confirmed) return

    const id = session.id
    const accessToken = token.trim()

    setBusy('Submitting decision')
    setError('')
    setNotice('')

    try {
      await approvalApi.submitDecision(
        id,
        accessToken,
        decision,
        reviewComments,
      )

      setComments('')
      setSession(null)

      const updated = await fetchRecord(id, accessToken)
      setSession(updated)
      setNotice(
        'Reviewer decision recorded. Resume the workflow separately.'
      )
    } catch (err) {
      setSession(null)
      setError(
        `${err.message}. Reload the approval before retrying. ` +
        'The server may already have recorded the decision.'
      )
    } finally {
      setBusy('')
    }
  }

  async function resumeWorkflow() {
    if (!canResume || busy) return

    if (!window.confirm('Resume this workflow from its saved checkpoint?')) {
      return
    }

    const id = session.id
    const accessToken = token.trim()

    setBusy('Resuming workflow')
    setError('')
    setNotice('')

    try {
      await approvalApi.resume(id, accessToken)

      const updated = await fetchRecord(id, accessToken)
      setSession(updated)
      setNotice(`Latest workflow status: ${updated.workflow.status}`)
    } catch (err) {
      setSession(null)
      setError(
        `${err.message}. Reload the workflow before retrying.`
      )
    } finally {
      setBusy('')
    }
  }

  const passedChecks = validation?.checks?.filter(
    check => check.passed === true
  ).length

  return (
    <>
      <PageHeader
        title="Human Approval Center"
        description="Review invoice approval requests and resume persistent AI workflows."
      />

      <div className="alert alert-info">
        <i className="bi bi-shield-check me-2" />
        Human approval records a procurement decision.
        It does not authorize or execute payment.
      </div>

      {error && (
        <div className="alert alert-danger" role="alert">{error}</div>
      )}

      {notice && (
        <div className="alert alert-success" role="status">{notice}</div>
      )}

      {busy && (
        <div className="alert alert-light border" role="status">
          <span className="spinner-border spinner-border-sm me-2" />
          {busy}. Please wait.
        </div>
      )}

      <div className="row g-4">
        <div className="col-xl-4">
          <section className="approval-panel">
            <h5>
              <i className="bi bi-person-lock me-2" />
              Reviewer authentication
            </h5>

            <form onSubmit={loadApproval}>
              <fieldset disabled={Boolean(busy)}>
                <label className="form-label mt-3" htmlFor="reviewer-token">
                  Authorized reviewer token
                </label>

                <input
                  id="reviewer-token"
                  className="form-control"
                  type="password"
                  autoComplete="off"
                  value={token}
                  required
                  onChange={event => {
                    setToken(event.target.value)
                    clearLoadedRecord()
                  }}
                />

                <div className="form-text">
                  Use the token for the required reviewer role.
                  Credentials are not saved in browser storage.
                </div>

                <label className="form-label mt-3" htmlFor="approval-workflow">
                  Workflow ID
                </label>

                <input
                  id="approval-workflow"
                  className="form-control"
                  value={workflowId}
                  required
                  placeholder="approval-..."
                  onChange={event => {
                    setWorkflowId(event.target.value)
                    clearLoadedRecord()
                  }}
                />

                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary mt-2"
                  onClick={() => {
                    setWorkflowId(demoWorkflow)
                    clearLoadedRecord()
                  }}
                >
                  Use demonstration workflow
                </button>

                <button
                  className="btn btn-primary w-100 mt-3"
                  type="submit"
                >
                  <i className="bi bi-search me-2" />
                  Load Approval
                </button>

                <button
                  type="button"
                  className="btn btn-outline-secondary w-100 mt-2"
                  onClick={() => {
                    setToken('')
                    setWorkflowId('')
                    clearLoadedRecord()
                  }}
                >
                  Clear credentials and record
                </button>
              </fieldset>
            </form>
          </section>

          <section className="approval-panel mt-4">
            <h5>Review process</h5>
            <ol className="approval-instructions">
              <li>Load an authorized approval request.</li>
              <li>Review invoice details and available evidence.</li>
              <li>Enter comments and record a decision.</li>
              <li>Resume the saved workflow.</li>
              <li>Inspect the final report and audit history.</li>
            </ol>

            <Link to="/workflows" className="btn btn-outline-primary w-100">
              Open AI Workflows
            </Link>
          </section>
        </div>

        <div className="col-xl-8">
          {!session ? (
            <section className="approval-panel text-center py-5">
              <i className="bi bi-clipboard-check approval-empty-icon" />
              <h5 className="mt-3">No approval loaded</h5>
              <p className="text-secondary mb-0">
                Enter a workflow ID and authorized reviewer token.
              </p>
            </section>
          ) : (
            <>
              <section className="approval-panel">
                <div className="d-flex justify-content-between align-items-center mb-3">
                  <h5 className="mb-0">
                    Approval #{approval.approval_id}
                  </h5>
                  <ApprovalStatus status={approval.status} />
                </div>

                <div className="approval-amount mb-4">
                  <small className="text-secondary">Invoice amount</small>
                  <h2 className="mt-1 mb-0">
                    {formatMoney(approval.invoice_amount, approval.currency)}
                  </h2>
                </div>

                <RecordDetails fields={[
                  ['Required reviewer', approval.required_role.replaceAll('_', ' ')],
                  ['Workflow status', <ApprovalStatus key="workflow-status" status={workflow.status} />],
                  ['Invoice document', `#${approval.document_id}`],
                  ['Extraction ID', `#${approval.extraction_id}`],
                  ['Policy document', `#${workflow.policy_document_id}`],
                  ['Execution mode', workflow.execution_mode],
                  ['Requested at', formatDateTime(approval.created_at)],
                  ['Decided at', formatDateTime(approval.decided_at)],
                  ['Reviewer ID', approval.reviewer_id],
                  ['Reviewer role', approval.reviewer_role],
                  ['Payment authorized',
                    approval.payment_authorized === false ? 'No' : 'Unexpected value'],
                  ['Completed steps', workflow.completed_steps?.length],
                ]} />

                {approval.comments && (
                  <div className="approval-comment mt-3">
                    <small className="text-secondary">Recorded reviewer comments</small>
                    <p className="mb-0 mt-1">{approval.comments}</p>
                  </div>
                )}
              </section>

              <section className="approval-panel mt-4">
                <h5>Invoice and validation evidence</h5>

                {extracted ? (
                  <RecordDetails fields={[
                    ['Invoice number', extracted.invoice_number],
                    ['Vendor', extracted.vendor_name],
                    ['Purchase order', extracted.purchase_order_number],
                    ['Vendor tax ID', extracted.vendor_tax_id],
                    ['Invoice date', extracted.invoice_date],
                    ['Due date', extracted.due_date],
                  ]} />
                ) : (
                  <p className="text-secondary">
                    Detailed extraction is not included in the current
                    workflow response.
                    Inspect the document and extraction in the Document Library.
                  </p>
                )}

                {validation && (
                  <>
                    <div className="d-flex justify-content-between mt-4">
                      <strong>Business validation</strong>
                      <ApprovalStatus status={validation.status} />
                    </div>

                    <p className="mt-2">
                      {passedChecks} of {validation.checks?.length} checks passed
                    </p>

                    <details>
                      <summary className="text-primary">
                        View individual validation checks
                      </summary>

                      <div className="mt-3">
                        {validation.checks?.map((check, index) => (
                          <div className="approval-check" key={index}>
                            <i className={`bi ${
                              check.passed
                                ? 'bi-check-circle text-success'
                                : 'bi-x-circle text-danger'
                            } me-2`} />
                            {check.message}
                          </div>
                        ))}
                      </div>
                    </details>

                    {validation.errors?.map((message, index) => (
                      <div className="text-danger mt-2" key={index}>
                        {message}
                      </div>
                    ))}

                    {validation.warnings?.map((message, index) => (
                      <div className="text-warning-emphasis mt-2" key={index}>
                        {message}
                      </div>
                    ))}
                  </>
                )}

                <Link to="/documents" className="btn btn-sm btn-outline-primary mt-3">
                  Open Document Library
                </Link>
              </section>

              <section className="approval-panel mt-4">
                <h5>Policy evidence</h5>

                {policy?.answer ? (
                  <>
                    <p className="approval-policy-answer"><FormattedAnswer value={policy.answer} /></p>

                    {policy.sources?.map((source, index) => (
                      <details className="approval-source" key={index}>
                        <summary>
                          {source.filename} - Page {source.page_number}
                        </summary>

                        <div className="small text-secondary mt-2">
                          Document #{source.document_id}
                          {' | '}Similarity: {source.similarity ?? 'Not provided'}
                        </div>

                        <div className="approval-source-text mt-2">
                          {source.content}
                        </div>
                      </details>
                    ))}
                  </>
                ) : (
                  <p className="text-secondary">
                    Policy evidence is not included in the current response.
                    Consult the Policy Assistant and trusted policy document.
                  </p>
                )}

                <Link to="/policy-assistant" className="btn btn-sm btn-outline-primary mt-3">
                  Open Policy Assistant
                </Link>
              </section>

              <section className="approval-panel mt-4">
                <h5>Reviewer decision</h5>

                {protectedDemo ? (
                  <div className="alert alert-light border mb-0">
                    <i className="bi bi-lock me-2" />
                    Protected demonstration record.
                    Approval decisions and workflow resumption are disabled.
                  </div>
                ) : (
                  <>
                    {canDecide ? (
                      <>
                        <label htmlFor="review-comments" className="form-label">
                          Reviewer comments
                        </label>

                        <textarea
                          id="review-comments"
                          className="form-control"
                          rows={4}
                          maxLength={2000}
                          value={comments}
                          disabled={Boolean(busy)}
                          onChange={event => setComments(event.target.value)}
                          placeholder="Record the reason for your decision."
                        />

                        <div className="form-text mb-3">
                          {comments.length}/2000 characters
                        </div>

                        <div className="d-flex flex-wrap gap-2">
                          <button
                            className="btn btn-success"
                            disabled={Boolean(busy) || !comments.trim()}
                            onClick={() => submitDecision('approved')}
                          >
                            <i className="bi bi-check-circle me-2" />
                            Approve
                          </button>

                          <button
                            className="btn btn-outline-danger"
                            disabled={Boolean(busy) || !comments.trim()}
                            onClick={() => submitDecision('rejected')}
                          >
                            <i className="bi bi-x-circle me-2" />
                            Reject
                          </button>
                        </div>
                      </>
                    ) : (
                      <p className="text-secondary">
                        No new reviewer decision is available for this state.
                      </p>
                    )}

                    <hr />

                    <button
                      className="btn btn-primary"
                      disabled={Boolean(busy) || !canResume}
                      onClick={resumeWorkflow}
                    >
                      <i className="bi bi-play-circle me-2" />
                      Resume Workflow
                    </button>

                    <div className="form-text mt-2">
                      Available after a reviewer decision when the workflow
                      remains paused at human approval.
                    </div>
                  </>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </>
  )
}