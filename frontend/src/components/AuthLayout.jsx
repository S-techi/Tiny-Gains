import { Link } from 'react-router-dom'

function AuthLayout({ children }) {
  return (
    <div className="tg-auth">
      <aside className="tg-auth-panel">
        <Link to="/" className="tg-auth-brand">
          <i className="bi bi-flower1" aria-hidden="true"></i>
          Tiny Gains
        </Link>

        <div>
          <p className="tg-auth-quote">
            Small steps, repeated every day, quietly become who you are.
          </p>
          <ul className="tg-auth-points">
            <li>
              <span className="tg-point-icon">
                <i className="bi bi-calendar-check" aria-hidden="true"></i>
              </span>
              Plan your week on Sunday
            </li>
            <li>
              <span className="tg-point-icon">
                <i className="bi bi-check2-circle" aria-hidden="true"></i>
              </span>
              Build tiny habits, with a two-minute version for hard days
            </li>
            <li>
              <span className="tg-point-icon">
                <i className="bi bi-journal-text" aria-hidden="true"></i>
              </span>
              Read your month back as a diary
            </li>
          </ul>
        </div>

        <p className="tg-auth-note">Your reflections belong only to you.</p>
      </aside>

      <main className="tg-auth-form-side">
        <Link to="/" className="tg-auth-mobile-brand">
          <i className="bi bi-flower1" aria-hidden="true"></i>
          Tiny Gains
        </Link>
        <div className="tg-auth-card">{children}</div>
      </main>
    </div>
  )
}

export default AuthLayout