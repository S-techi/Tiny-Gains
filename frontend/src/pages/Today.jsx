import { useAuth } from '../context/AuthContext.jsx'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 18) return 'Good afternoon'
  return 'Good evening'
}

function Today() {
  const { user } = useAuth()

  return (
    <>
      <h2 className="tg-heading mb-4">
        {greeting()}, {user.name}
      </h2>
      <div className="tg-card tg-empty">
        <i className="bi bi-sun" aria-hidden="true"></i>
        <h2>Your day will appear here</h2>
        <p>
          Today's plan, your habits and your evening reflection are coming in the next steps.
        </p>
      </div>
    </>
  )
}

export default Today