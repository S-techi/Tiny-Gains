import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from './Sidebar.jsx'
import TopBar, { titleFor } from './TopBar.jsx'

function AppShell() {
  const { pathname } = useLocation()

  // Page title in the browser tab, and back to the top on every page change
  useEffect(() => {
    document.title = `${titleFor(pathname)} · Tiny Gains`
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="tg-shell">
      <Sidebar />
      <div className="tg-shell-main">
        <TopBar />
        <main className="tg-content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export default AppShell