import { Routes, Route } from 'react-router-dom'
import Home from './pages/Home.jsx'
import Login from './pages/Login.jsx'
import Signup from './pages/Signup.jsx'
import Today from './pages/Today.jsx'
import ComingSoon from './pages/ComingSoon.jsx'
import NotFound from './pages/NotFound.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
import PublicOnlyRoute from './routes/PublicOnlyRoute.jsx'
import AppShell from './layout/AppShell.jsx'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />

      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/today" element={<Today />} />
          <Route path="/plan" element={<ComingSoon title="Plan your week" icon="bi-calendar-week" />} />
          <Route path="/progress" element={<ComingSoon title="Your progress" icon="bi-graph-up" />} />
          <Route path="/diary" element={<ComingSoon title="Your monthly diary" icon="bi-journal-richtext" />} />
          <Route path="/journal" element={<ComingSoon title="Your journal" icon="bi-journal-text" />} />
          <Route path="/habits" element={<ComingSoon title="My habits" icon="bi-check2-square" />} />
          <Route path="/settings" element={<ComingSoon title="Settings" icon="bi-gear" />} />
          <Route
            path="/support"
            element={
              <ComingSoon
                title="Buy the developer a coffee"
                icon="bi-cup-hot"
                message="The M-Pesa coffee page is coming soon. Thank you for the kindness."
              />
            }
          />
        </Route>
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

export default App