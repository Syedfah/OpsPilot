import FormattedAnswer from './FormattedAnswer'
import RecordDetails from './RecordDetails'
import { formatMoney, formatDateTime } from '../utils/formatters'

const stages = [
  ['document_processing', 'Document processing', 'file-earmark-pdf'],
  ['invoice_extraction', 'AI invoice extraction', 'stars'],
  ['invoice_validation', 'Invoice validation', 'shield-check'],
  ['policy_analysis', 'Policy analysis', 'book'],
  ['approval_eligibility', 'Approval eligibility', 'person-check'],
  ['approval_request', 'Approval request', 'clipboard'],
  ['human_approval', 'Human approval', 'person-badge'],
  ['report_aggregation', 'Final report', 'file-earmark-check'],
]

function label(value) {
  return String(value ?? 'unknown').replaceAll('_', ' ')
}

function WorkflowStatus({ value }) {
  const colors = {
    completed: 'success',
    approved: 'success',
    valid: 'success',
    running: 'primary',
    queued: 'secondary',
    pending: 'warning',
    awaiting_approval: 'warning',
    needs_review: 'warning',
    needs_reconciliation: 'warning',
    rejected: 'danger',
    failed: 'danger',
    ineligible: 'danger',
  }

  return (
    <span className={`badge text-bg-${colors[value] || 'secondary'} text-capitalize`}>
      {label(value)}
    </span>
  )
}

function duration(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(4)} s`
    : 'Not recorded'
}

export default function WorkflowExecution({ workflow, snapshot = false }) {
  if (!workflow) return null

  const completed = workflow.completed_steps || []
  const next = workflow.next_nodes || []
  const metrics = workflow.node_metrics || []
  const report = workflow.final_report
  const validation = report?.validation
  const checks = validation?.checks || []
  const passed = checks.filter(check => check.passed === true).length
  const approval = workflow.approval_result || report?.approval
  const extracted = report?.extracted_data
  const policy = report?.policy

  const maximum = Math.max(
    0.001,
    ...metrics.map(item => Number(item.duration_seconds) || 0),
  )

  return (
    <div className="workflow-results">
      <section className="workflow-card">
        <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <h5 className="mb-0">Workflow execution</h5>
          <WorkflowStatus value={workflow.status} />
        </div>

        <div className={`alert ${snapshot ? 'alert-warning' : 'alert-info'}`}>
          {snapshot
            ? 'Historical worker snapshot. Load the persistent workflow for the latest approval state.'
            : 'Persistent workflow state returned by the backend.'}
        </div>

        <RecordDetails fields={[
          ['Workflow ID', workflow.thread_id],
          ['Execution mode', label(workflow.execution_mode)],
          ['Invoice document', workflow.document_id],
          ['Policy document', workflow.policy_document_id],
          ['Current step', label(workflow.current_step)],
          ['Completed steps', completed.length],
          ['Approval status', <WorkflowStatus key="approval-status" value={workflow.approval_status} />],
          ['Payment authorized', workflow.payment_authorized === false ? 'No' : 'Not confirmed'],
        ]} />

        <div className="workflow-stage-list mt-4">
          {stages.map(([id, title, icon]) => {
            const done = completed.includes(id)
            const waiting = next.includes(id)

            return (
              <div
                key={id}
                className={`workflow-stage ${done ? 'stage-done' : waiting ? 'stage-waiting' : ''}`}
              >
                <div className="workflow-stage-icon">
                  <i className={`bi bi-${icon}`} />
                </div>

                <div className="flex-grow-1">
                  <div className="fw-medium">{title}</div>
                  <small className="text-secondary">
                    {done
                      ? 'Completed'
                      : waiting
                        ? 'Next scheduled step'
                        : 'Not recorded as completed'}
                  </small>
                </div>

                <i className={`bi bi-${done ? 'check-circle-fill text-success' : waiting ? 'clock text-warning' : 'circle text-secondary'}`} />
              </div>
            )
          })}
        </div>
      </section>

      {!!workflow.supervisor_decisions?.length && (
        <section className="workflow-card">
          <h5>Supervisor decisions</h5>

          <div className="d-flex flex-wrap gap-2 mt-3">
            {workflow.supervisor_decisions.map((decision, index) => (
              <span className="workflow-decision" key={index}>
                {index + 1}. {label(decision)}
              </span>
            ))}
          </div>
        </section>
      )}

      {!!metrics.length && (
        <section className="workflow-card">
          <h5>Node execution metrics</h5>

          <p className="text-secondary small">
            Recorded node durations, not total workflow elapsed time.
            Parallel nodes may overlap.
          </p>

          {metrics.map((metric, index) => (
            <div className="mb-3" key={index}>
              <div className="d-flex justify-content-between gap-2 small mb-1">
                <span className="text-capitalize">{label(metric.node)}</span>
                <strong>{duration(metric.duration_seconds)}</strong>
              </div>

              <div className="progress" style={{ height: 8 }}>
                <div
                  className="progress-bar"
                  style={{
                    width: `${Math.min(100, Math.max(0, Number(metric.duration_seconds) || 0) / maximum * 100)}%`,
                  }}
                />
              </div>

              <small className="text-secondary">
                Recorded status: {label(metric.status)}
              </small>
            </div>
          ))}
        </section>
      )}

      {!!workflow.errors?.length && (
        <section className="workflow-card">
          <h5 className="text-danger">Workflow errors</h5>
          {workflow.errors.map((error, index) => (
            <div className="alert alert-danger mb-2" key={index}>
              {String(error)}
            </div>
          ))}
        </section>
      )}

      {!!workflow.interrupts?.length && (
        <section className="workflow-card">
          <h5>Workflow interrupts</h5>
          {workflow.interrupts.map((interrupt, index) => (
            <div className="alert alert-warning" key={index}>
              <strong>{label(interrupt.type)}</strong>
              <div>Required role: {label(interrupt.required_role)}</div>
              <div>Approval ID: {interrupt.approval_id ?? 'Not provided'}</div>
            </div>
          ))}
        </section>
      )}

      {approval && (
        <section className="workflow-card">
          <h5>Human approval</h5>

          <RecordDetails fields={[
            ['Approval ID', approval.approval_id],
            ['Required role', label(approval.required_role)],
            ['Invoice amount', formatMoney(approval.invoice_amount, approval.currency)],
            ['Status', <WorkflowStatus key="decision-status" value={approval.status} />],
            ['Reviewer', approval.reviewer_id],
            ['Decision time', formatDateTime(approval.decided_at)],
            ['Comments', approval.comments],
          ]} />

          <div className="alert alert-light border mt-3 mb-0">
            Human approval does not authorize payment.
          </div>
        </section>
      )}

      {report && (
        <section className="workflow-card">
          <h5>Final workflow report</h5>

          {extracted && (
            <>
              <h6 className="mt-4">Extracted invoice information</h6>
              <RecordDetails fields={[
                ['Invoice number', extracted.invoice_number],
                ['Vendor', extracted.vendor_name],
                ['Vendor tax ID', extracted.vendor_tax_id],
                ['Purchase order', extracted.purchase_order_number],
                ['Invoice date', extracted.invoice_date],
                ['Due date', extracted.due_date],
                ['Amount', formatMoney(extracted.invoice_amount, extracted.currency)],
                ['Extraction ID', report.extraction_id],
              ]} />
            </>
          )}

          {validation && (
            <>
              <div className="d-flex justify-content-between align-items-center mt-4 mb-3">
                <h6 className="mb-0">Business validation</h6>
                <WorkflowStatus value={validation.status} />
              </div>

              <div className="workflow-validation-summary mb-3">
                <strong>{passed}/{checks.length}</strong>
                <span> validation checks passed</span>
              </div>

              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th>Field</th>
                      <th>Result</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {checks.map((check, index) => (
                      <tr key={index}>
                        <td>{label(check.field)}</td>
                        <td>
                          <span className={`badge text-bg-${check.passed === true ? 'success' : 'danger'}`}>
                            {check.passed === true ? 'Passed' : 'Failed'}
                          </span>
                        </td>
                        <td>{check.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {(validation.errors || []).map((error, index) => (
                <div className="alert alert-danger" key={`error-${index}`}>
                  {String(error)}
                </div>
              ))}

              {(validation.warnings || []).map((warning, index) => (
                <div className="alert alert-warning" key={`warning-${index}`}>
                  {String(warning)}
                </div>
              ))}
            </>
          )}

          {policy && (
            <>
              <h6 className="mt-4">Policy recommendation</h6>
              <div className="workflow-policy-answer">
                <FormattedAnswer value={policy.answer || 'No answer returned.'} />
              </div>

              {(policy.sources || []).map((source, index) => (
                <details className="workflow-source mt-3" key={index}>
                  <summary>
                    {source.filename} — Page {source.page_number}
                  </summary>
                  <small className="text-secondary">
                    Similarity: {source.similarity ?? 'Not recorded'}
                  </small>
                  <div className="workflow-source-content mt-2">
                    {source.content}
                  </div>
                </details>
              ))}
            </>
          )}
        </section>
      )}

      <section className="workflow-card">
        <details>
          <summary>Inspect raw workflow response</summary>
          <pre className="workflow-json mt-3">
            {JSON.stringify(workflow, null, 2)}
          </pre>
        </details>
      </section>
    </div>
  )
}
