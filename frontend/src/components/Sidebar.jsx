import Icon from './Icon'

const navigation = [
  { id: 'dashboard', label: 'Dashboard', icon: 'dashboard' },
  { id: 'playground', label: 'AI Agent Playground', icon: 'chat' },
  { id: 'inspector', label: 'Action Inspector', icon: 'inspector' },
  { id: 'approvals', label: 'Approval Centre', icon: 'approvals' },
  { id: 'audit', label: 'Audit Logs', icon: 'audit' },
  { id: 'settings', label: 'Settings', icon: 'settings' },
]

export default function Sidebar({ activePage, onNavigate, open, onClose, pendingCount = 0 }) {
  return (
    <>
      {open && <button className="sidebar-backdrop" aria-label="Close menu" onClick={onClose} />}
      <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <span className="brand-mark"><Icon name="shield" size={21} /></span>
          <span>ActionShield</span>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <p className="nav-label">Workspace</p>
          {navigation.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${activePage === item.id ? 'nav-item-active' : ''}`}
              onClick={() => onNavigate(item.id)}
              type="button"
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
              {item.id === 'approvals' && pendingCount > 0 && (
                <span className="nav-count">{pendingCount}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="environment-dot" />
          <div>
            <strong>System operational</strong>
            <span>LOCAL DEVELOPMENT · SIMULATED ENVIRONMENT</span>
          </div>
        </div>
      </aside>
    </>
  )
}
