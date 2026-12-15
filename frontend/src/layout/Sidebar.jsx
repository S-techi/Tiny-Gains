import { useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import Avatar from '../components/Avatar.jsx'
import { useAuth } from '../context/AuthContext.jsx'

const MAIN_LINKS = [
  { to: '/today', label: 'Today', icon: 'bi-sun' },
  { to: '/plan', label: 'Plan', icon: 'bi-calendar-week' },
  { to: '/progress', label: 'Progress', icon: 'bi-graph-up' },
  { to: '/diary', label: 'Diary', icon: 'bi-journal-richtext' },
]

const MORE_LINKS = [
  { to: '/habits', label: 'My habits', icon: 'bi-check2-square' },
  { to: '/settings', label: 'Settings', icon: 'bi-gear' },
]

const linkClass = ({ isActive }) => `tg-nav-link${isActive ? ' active' : ''}`

function Sidebar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()

  const onMorePage = MORE_LINKS.some((link) => pathname.startsWith(link.to))
  const [moreOpen, setMoreOpen] = useState(onMorePage)
  const showMore = moreOpen || onMorePage

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <aside className="tg-sidebar">
      <Link to="/today" className="tg-sidebar-brand">
        <i className="bi bi-flower1" aria-hidden="true"></i>
        Tiny Gains
      </Link>

      <nav className="tg-nav" aria-label="Main">
        {MAIN_LINKS.map((link) => (
          <NavLink key={link.to} to={link.to} className={linkClass}>
            <i className={`bi ${link.icon}`} aria-hidden="true"></i>
            {link.label}
          </NavLink>
        ))}

        <button
          type="button"
          className="tg-nav-link tg-nav-more"
          onClick={() => setMoreOpen(!showMore)}
          aria-expanded={showMore}
        >
          <i className="bi bi-three-dots" aria-hidden="true"></i>
          More
          <i className={`bi ${showMore ? 'bi-chevron-up' : 'bi-chevron-down'} tg-chevron`} aria-hidden="true"></i>
        </button>

        {showMore && (
          <div className="tg-subnav">
            {MORE_LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} className={linkClass}>
                <i className={`bi ${link.icon}`} aria-hidden="true"></i>
                {link.label}
              </NavLink>
            ))}
          </div>
        )}
      </nav>

      <div className="tg-sidebar-bottom">
        <Link to="/support" className="tg-coffee-btn">
          <i className="bi bi-cup-hot" aria-hidden="true"></i>
          Buy developer coffee
        </Link>
        <div className="tg-sidebar-user">
          <Link to="/settings/profile" className="tg-sidebar-me" title="Your profile">
            <Avatar user={user} size={28} />
            <span className="tg-user-name">{user?.name}</span>
          </Link>
          <button type="button" className="btn tg-logout" onClick={handleLogout}>
            Log out
          </button>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar