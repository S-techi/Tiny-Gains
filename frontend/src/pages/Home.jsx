import { Link } from 'react-router-dom'

function Home() {
  return (
    <div className="container py-5">
      <h1>Tiny Gains</h1>
      <p>Plan your week. Build your habits. Remember your month.</p>
      <div className="d-flex gap-2">
        <Link to="/signup" className="btn btn-primary">Get started</Link>
        <Link to="/login" className="btn btn-outline-primary">Log in</Link>
      </div>
    </div>
  )
}

export default Home