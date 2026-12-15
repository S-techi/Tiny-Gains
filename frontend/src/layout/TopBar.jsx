import { Link, useLocation } from 'react-router-dom'
import Avatar from '../components/Avatar.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import { useTheme } from '../context/ThemeContext.jsx'

export const PAGE_TITLES = {
  '/today': 'Today',
  '/plan': 'Plan',
  '/progress': 'Progress',
  '/diary': 'Diary',
  '/journal': 'Journal',
  '/habits': 'My habits',
  '/settings': 'Settings',
  '/support': 'Buy developer coffee',
  '/confirm-email': 'Confirm email',
}

export function titleFor(pathname) {
  const match = Object.keys(PAGE_TITLES).find((path) => pathname.startsWith(path))
  return match ? PAGE_TITLES[match] : 'Tiny Gains'
}

function TopBar() {
  const { pathname } = useLocation()
  const { user, streak } = useAuth() // your name and your real streak
  const { theme, toggleTheme } = useTheme()

  const today = new Date().toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })

  return (
    <header className="tg-topbar">
      <div className="tg-topbar-title">
        <h1>{titleFor(pathname)}</h1>
        <span className="tg-topbar-date">{today}</span>
      </div>

      <div className="tg-topbar-right">
        <span className="tg-streak-chip">
          <i className="bi bi-fire" aria-hidden="true"></i>
          {streak} {streak === 1 ? 'day' : 'days'}
        </span>
        <button
          type="button"
          className="tg-icon-btn"
          onClick={toggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          <i className={`bi ${theme === 'dark' ? 'bi-sun' : 'bi-moon'}`} aria-hidden="true"></i>
        </button>
        {user?.name && (
          <Link to="/settings/profile" className="tg-topbar-user" title="Your profile">
            <Avatar user={user} size={32} />
            <span>{user.name}</span>
          </Link>
        )}
      </div>
    </header>
  )
}

export default TopBar