import Icon from './Icon'

export default function Header({ title, subtitle, backendStatus, onMenu }) {
  return (
    <header className="topbar">
      <button className="mobile-menu" type="button" onClick={onMenu} aria-label="Open menu">
        <Icon name="menu" size={20} />
      </button>
      <div className="page-heading">
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      <div className="topbar-actions">
        <label className="search-box">
          <Icon name="search" size={16} />
          <input type="search" placeholder="Search activity" aria-label="Search activity" />
        </label>
        <button className="icon-button" type="button" aria-label="Notifications">
          <Icon name="bell" size={18} />
        </button>
        <div className="user-avatar" title="Administrator">AS</div>
      </div>
    </header>
  )
}
