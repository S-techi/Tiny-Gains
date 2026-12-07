import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

// Login and sign-up pages: if you are already logged in, go to Today.
// (Later, people who have not finished setup will go to /setup instead.)
function PublicOnlyRoute() {
  const { user, loading } = useAuth()

  if (loading) {
    return <div className="tg-center-screen">Loading...</div>
  }

  if (user) {
    return <Navigate to="/today" replace />
  }

  return <Outlet />
}

export default PublicOnlyRoute