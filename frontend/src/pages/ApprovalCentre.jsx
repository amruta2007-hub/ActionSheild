import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/Icon'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { approveExecution, getPendingApprovals, rejectExecution } from '../services/api'
import { getOriginalInstruction, getRecipientLabel } from './approvalDisplay'

function formatTime(value) {
  if (!value) return 'Unknown'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

export default function ApprovalCentre() {
  const [approvals, setApprovals] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState(null)
  const [approverIdentity, setApproverIdentity] = useState('')
  const [approverKey, setApproverKey] = useState('')
  const [submitting, setSubmitting] = useState({})
  const [resolved, setResolved] = useState({})

  const loadApprovals = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await getPendingApprovals()
      setApprovals(data.pending_approvals || [])
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadApprovals()
  }, [loadApprovals])

  async function handleDecision(requestId, decision) {
    const identity = approverIdentity.trim()
    const key = approverKey.trim()
    if (!identity || !key) {
      setMessage({ tone: 'error', text: 'Enter the prototype approver identity and key before continuing.' })
      return
    }
    if (submitting[requestId]) return

    setSubmitting((current) => ({ ...current, [requestId]: true }))
    setMessage(null)
    try {
      const result = decision === 'approve'
        ? await approveExecution(requestId, identity, key)
        : await rejectExecution(requestId, identity, key)
      setResolved((current) => ({ ...current, [requestId]: decision === 'approve' ? 'APPROVED' : 'REJECTED' }))
      setMessage({
        tone: 'success',
        text: `${decision === 'approve' ? 'Approved' : 'Rejected'} request ${requestId}. ${result.status}.`,
      })
      await loadApprovals()
    } catch (actionError) {
      setMessage({ tone: 'error', text: actionError.message })
    } finally {
      setSubmitting((current) => ({ ...current, [requestId]: false }))
    }
  }

  if (loading) return <LoadingState label="Loading pending approvals..." />
  if (error) return <ErrorState message={error} onRetry={loadApprovals} />

  return (
    <div className="approval-page">
      <section className="approval-toolbar panel">
        <div>
          <p className="panel-kicker">Prototype human review</p>
          <h2>Prototype approval identity</h2>
        </div>
        <div className="approver-input">
          <label>
            <span>Prototype identity</span>
            <input
              value={approverIdentity}
              onChange={(event) => setApproverIdentity(event.target.value)}
              placeholder="security-admin"
            />
          </label>
          <label>
            <span>Prototype key</span>
            <input
              type="password"
              value={approverKey}
              onChange={(event) => setApproverKey(event.target.value)}
              placeholder="Server environment key"
            />
          </label>
        </div>
      </section>

      {message && (
        <div className={`notice notice-${message.tone}`} role={message.tone === 'error' ? 'alert' : 'status'}>
          {message.text}
        </div>
      )}

      {approvals.length === 0 ? (
        <section className="panel approval-empty-panel">
          <EmptyState
            title="No pending approvals"
            message="Sensitive actions will appear here while waiting for human review."
          />
        </section>
      ) : (
        <div className="approval-list">
          {approvals.map((approval) => (
            <article className="approval-card" key={approval.request_id}>
              <div className="approval-card-main">
                <blockquote className="approval-original-instruction">
                  <span>Original user instruction</span>
                  <p>{getOriginalInstruction(approval)}</p>
                </blockquote>
                <div className="approval-heading">
                  <div className="approval-icon"><Icon name="approvals" size={18} /></div>
                  <div>
                    <p className="approval-request-id">{approval.request_id}</p>
                    <h2>{approval.action_type}</h2>
                  </div>
                  <StatusBadge status={resolved[approval.request_id] || 'PENDING'} />
                </div>
                <div className="approval-details">
                  <div><span>Agent</span><strong>{approval.actor_name}</strong></div>
                  <div><span>Action</span><strong>{approval.action_type}</strong></div>
                  <div><span>Target</span><strong>{approval.target_resource}</strong></div>
                  {getRecipientLabel(approval.recipient) && (
                    <div><span>Recipient</span><strong>{getRecipientLabel(approval.recipient)}</strong></div>
                  )}
                  {approval.data_classification && (
                    <div><span>Classification</span><strong>{approval.data_classification}</strong></div>
                  )}
                  <div><span>Risk</span><strong>{approval.risk_score} / 100 · {approval.risk_level}</strong></div>
                  <div><span>Requested</span><strong>{formatTime(approval.requested_at)}</strong></div>
                </div>
                {approval.decision_explanation && (
                  <div className="approval-explanation">
                    <span>Security explanation</span>
                    <p>{approval.decision_explanation}</p>
                  </div>
                )}
              </div>
              <div className="approval-actions">
                <button
                  type="button"
                  className="button-secondary"
                  disabled={Boolean(submitting[approval.request_id])}
                  onClick={() => handleDecision(approval.request_id, 'reject')}
                >
                  Reject
                </button>
                <button
                  type="button"
                  className="button-primary"
                  disabled={Boolean(submitting[approval.request_id])}
                  onClick={() => handleDecision(approval.request_id, 'approve')}
                >
                  {submitting[approval.request_id] ? 'Submitting...' : 'Approve'}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
