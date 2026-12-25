import Icon from '../components/Icon'

export default function PlaceholderPage({ title, description, icon = 'shield' }) {
  return (
    <div className="placeholder-page">
      <div className="placeholder-icon"><Icon name={icon} size={28} /></div>
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  )
}
