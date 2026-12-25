import { useEffect, useMemo, useState } from 'react'
import Icon from '../components/Icon'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { getAuditLogs } from '../services/api'

function formatTime(value) {
  if (!value) return 'Unknown'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

export default function AuditLogs() {
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [decision, setDecision] = useState('ALL')
  const [actionType, setActionType] = useState('ALL')

  async function loadLogs() {
    setLoading(true)
    setError('')
    try {
      const data = await getAuditLogs()
      setLogs(data.audit_logs || [])
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadLogs()
  }, [])

  const actionTypes = useMemo(
    () => ['ALL', ...new Set(logs.map((log) => log.action_type).filter(Boolean))],
    [logs],
  )

  const filteredLogs = useMemo(() => {
    const term = search.trim().toLowerCase()
    return logs.filter((log) => {
      const matchesSearch = !term || [
        log.request_id,
        log.actor_name,
        log.action_type,
        log.target_resource,
        log.security_decision,
        log.execution_status,
      ].some((value) => String(value || '').toLowerCase().includes(term))
      const matchesDecision = decision === 'ALL' || log.security_decision === decision
      const matchesAction = actionType === 'ALL' || log.action_type === actionType
      return matchesSearch && matchesDecision && matchesAction
    })
  }, [logs, search, decision, actionType])

  if (loading) return <LoadingState label="Loading audit records..." />
  if (error) return <ErrorState message={error} onRetry={loadLogs} />

  return (
    <section className="panel audit-page">
      <div className="audit-toolbar">
        <label className="audit-search">
          <Icon name="search" size={16} />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search request, actor or resource"
          />
        </label>
        <div className="audit-filters">
          <select value={decision} onChange={(event) => setDecision(event.target.value)} aria-label="Filter by decision">
            <option value="ALL">All decisions</option>
            <option value="ALLOW">ALLOW</option>
            <option value="REVIEW">REVIEW</option>
            <option value="BLOCK">BLOCK</option>
          </select>
          <select value={actionType} onChange={(event) => setActionType(event.target.value)} aria-label="Filter by action">
            {actionTypes.map((type) => <option key={type} value={type}>{type === 'ALL' ? 'All actions' : type}</option>)}
          </select>
        </div>
      </div>

      {filteredLogs.length === 0 ? (
        <EmptyState
          title={logs.length ? 'No matching audit records' : 'No audit records yet'}
          message={logs.length ? 'Try changing the search or filters.' : 'Security decisions and execution events will appear here.'}
        />
      ) : (
        <div className="table-wrap audit-table-wrap">
          <table className="activity-table audit-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Request ID</th>
                <th>Actor</th>
                <th>Action</th>
                <th>Target</th>
                <th>Decision</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {filteredLogs.map((log) => (
                <tr key={`${log.request_id}-${log.audit_id}`}>
                  <td className="time-cell">{formatTime(log.created_at)}</td>
                  <td><span className="request-id">{log.request_id}</span></td>
                  <td>{log.actor_name || 'Unknown'}</td>
                  <td><strong className="action-name">{log.action_type}</strong></td>
                  <td><span className="resource-text">{log.target_resource || '—'}</span></td>
                  <td><StatusBadge decision={log.security_decision} /></td>
                  <td><StatusBadge status={log.execution_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
