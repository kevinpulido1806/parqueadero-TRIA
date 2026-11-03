import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Login from './pages/Login'
import ClienteDashboard from './pages/ClienteDashboard'
import PanelGestion from './pages/PanelGestion'
import { obtenerSesion } from './services/api'

function RutaProtegida({ roles, children }) {
  const sesion = obtenerSesion()
  if (!sesion) return <Navigate to="/login" />
  if (!roles.includes(sesion.usuario.rol)) return <Navigate to="/login" />
  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/login" />} />
        <Route path="/login" element={<Login />} />
        <Route
          path="/cliente"
          element={<RutaProtegida roles={['cliente']}><ClienteDashboard /></RutaProtegida>}
        />
        <Route
          path="/gestion"
          element={<RutaProtegida roles={['operador', 'administrador']}><PanelGestion /></RutaProtegida>}
        />
      </Routes>
    </BrowserRouter>
  )
}