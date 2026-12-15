import { Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home.jsx'
import Login from './pages/Login.jsx'
import Signup from './pages/Signup.jsx'
import Today from './pages/Today.jsx'
import Plan from './pages/Plan.jsx'
import Progress from './pages/Progress.jsx'
import Diary from './pages/Diary.jsx'
import Support from './pages/Support.jsx'
import Settings from './pages/Settings.jsx'
import Profile from './pages/settings/Profile.jsx'
import Reminders from './pages/settings/Reminders.jsx'
import ConfirmEmail from './pages/ConfirmEmail.jsx'
import NotFound from './pages/NotFound.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
import PublicOnlyRoute from './routes/PublicOnlyRoute.jsx'
import AppShell from './layout/AppShell.jsx'
import Habits from './pages/Habits.jsx'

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
          <Route path="/plan" element={<Plan />} />
          <Route path="/progress" element={<Progress />} />
          <Route path="/diary" element={<Diary />} />
          <Route path="/diary/:month" element={<Diary />} />
          <Route path="/habits" element={<Habits />} />
          <Route path="/settings" element={<Settings />}>
            <Route index element={<Navigate to="profile" replace />} />
            <Route path="profile" element={<Profile />} />
            <Route path="reminders" element={<Reminders />} />
          </Route>
          <Route path="/confirm-email" element={<ConfirmEmail />} />
          <Route path="/support" element={<Support />} />
        </Route>
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

export default App