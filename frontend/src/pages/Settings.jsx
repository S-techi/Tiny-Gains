import { NavLink, Outlet } from 'react-router-dom'

// One link per settings tab. More tabs (Data, for example) can be added here later.
const TABS = [
  { to: '/settings/profile', label: 'Profile', icon: 'bi-person' },
  { to: '/settings/reminders', label: 'Reminders', icon: 'bi-bell' },
]

function Settings() {
  return (
    <div className="tg-settings">
      <nav className="tg-settings-tabs" aria-label="Settings">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            className={({ isActive }) => `tg-settings-tab${isActive ? ' active' : ''}`}
          >
            <i className={`bi ${tab.icon}`} aria-hidden="true"></i>
            {tab.label}
          </NavLink>
        ))}
      </nav>

      <div className="tg-settings-body">
        <Outlet />
      </div>
    </div>
  )
}

export default Settings