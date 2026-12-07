import { Link } from 'react-router-dom'

function NotFound() {
  return (
    <div className="tg-center-screen">
      <div className="text-center">
        <h1>We could not find that page</h1>
        <p className="text-muted">It may have moved, or the link may be mistyped.</p>
        <Link to="/" className="btn btn-primary">Back to home</Link>
      </div>
    </div>
  )
}

export default NotFound