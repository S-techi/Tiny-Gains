 import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import 'bootstrap/dist/css/bootstrap.min.css'
import 'bootstrap-icons/font/bootstrap-icons.css'
import 'bootstrap/dist/js/bootstrap.bundle.min.js'
import './css/theme.css'
import './css/dark.css'
import './css/auth.css'
import './css/shell.css'

import './css/today.css'
import './css/plan.css'
import './css/progress.css'
import './css/diary.css'
import './css/dayview.css'
import './css/support.css'
import './index.css'
import './css/habits.css'
import './css/settings.css'
import './css/profile.css'

import App from './App.jsx'
import { AuthProvider } from './context/AuthContext.jsx'
import { ThemeProvider } from './context/ThemeContext.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  </StrictMode>
)