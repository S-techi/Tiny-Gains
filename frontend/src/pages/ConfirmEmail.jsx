import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { confirmEmailChange } from '../api/profile.js'
import { useAuth } from '../context/AuthContext.jsx'

// The page the link in the "confirm your new email" message opens
function ConfirmEmail() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const { user, updateUser } = useAuth()
  const [state, setState] = useState(token ? 'working' : 'missing') // working | done | failed | missing
  const [message, setMessage] = useState('')
  const startedFor = useRef(null) // so the link is only used once, even while developing

  useEffect(() => {
    if (!token || startedFor.current === token) return
    startedFor.current = token
    confirmEmailChange(token)
      .then((me) => {
        updateUser(me)
        setState('done')
      })
      .catch((err) => {
        setMessage(err.message)
        setState('failed')
      })
  }, [token, updateUser])

  return (
    <div className="tg-card tg-set-message" aria-live="polite">
      {state === 'working' && (
        <>
          <i className="bi bi-hourglass-split" aria-hidden="true"></i>
          <h2>Confirming your new email...</h2>
        </>
      )}

      {state === 'done' && (
        <>
          <i className="bi bi-check-circle" aria-hidden="true"></i>
          <h2>Your email is updated</h2>
          <p>
            From now on, log in with <strong>{user && user.email}</strong>. Reminders will go there too.
          </p>
          <Link to="/settings/profile" className="btn btn-primary">Back to my profile</Link>
        </>
      )}

      {state === 'failed' && (
        <>
          <i className="bi bi-info-circle" aria-hidden="true"></i>
          <h2>We could not confirm that</h2>
          <p>{message}</p>
          <Link to="/settings/profile" className="btn btn-primary">Go to my profile</Link>
        </>
      )}

      {state === 'missing' && (
        <>
          <i className="bi bi-info-circle" aria-hidden="true"></i>
          <h2>This link is incomplete</h2>
          <p>Please open the whole link from the email, or ask for a new one in your profile.</p>
          <Link to="/settings/profile" className="btn btn-primary">Go to my profile</Link>
        </>
      )}
    </div>
  )
}

export default ConfirmEmail