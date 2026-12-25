import Icon from './Icon'
import { StatusBadge } from './StatusBadge'
import { EmptyState } from './States'

function formatTime(value) {
  if (!value) return 'Unknown'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en', {
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export default function ActivityTable({ activities }) {
  if (!activities.length) {
    return (
      <EmptyState
        title="No security activity yet"
        message="Evaluated actions and approval events will appear here."
      />
    )
  }

  return (
    <div className="table-wrap">
      <table className="activity-table">
        <thead>
          <tr>
            <th>Action</th>
            <th>Actor</th>
            <th>Target</th>
            <th>Decision</th>
            <th>Risk</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          {activities.map((activity, index) => (
            <tr key={`${activity.request_id || 'activity'}-${activity.audit_id || index}`}>
              <td>
                <div className="action-cell">
                  <span className="action-icon"><Icon name="shield" size={15} /></span>
                  <strong>{activity.action_type || 'Unknown action'}</strong>
                </div>
              </td>
              <td>{activity.actor_name || 'Unknown actor'}</td>
              <td><span className="resource-text">{activity.target_resource || 'Unknown target'}</span></td>
              <td><StatusBadge decision={activity.security_decision} /></td>
              <td>
                <span className={`risk-label risk-${String(activity.risk_level || 'unknown').toLowerCase()}`}>
                  {activity.risk_level || '—'}
                </span>
              </td>
              <td className="time-cell">{formatTime(activity.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
