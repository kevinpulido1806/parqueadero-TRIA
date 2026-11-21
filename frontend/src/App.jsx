import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home'
import Login from './pages/Login'
import Registro from './pages/Registro'
import Verificar2FA from './pages/Verificar2FA'
import ClienteDashboard from './pages/ClienteDashboard'
import HistorialReservas from './pages/HistorialReservas'
import PanelOperador from './pages/PanelOperador'
import PanelAdmin from './pages/PanelAdmin'
import PanelSuperadmin from './pages/PanelSuperadmin'
import PagoResultado from './pages/PagoResultado'
import { obtenerSesion } from './services/api'

// Solo deja pasar a los roles indicados; a los demás los manda a /login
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
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/registro" element={<Registro />} />
        <Route path="/verificar" element={<Verificar2FA modo="login" />} />
        <Route path="/verificar-registro" element={<Verificar2FA modo="registro" />} />

        {/* Cliente */}
        <Route
          path="/app/mapa"
          element={<RutaProtegida roles={['cliente']}><ClienteDashboard /></RutaProtegida>}
        />
        <Route
          path="/app/historial"
          element={<RutaProtegida roles={['cliente']}><HistorialReservas /></RutaProtegida>}
        />
        <Route
          path="/pago/resultado"
          element={<RutaProtegida roles={['cliente']}><PagoResultado /></RutaProtegida>}
        />

        {/* Personal */}
        <Route
          path="/operador"
          element={<RutaProtegida roles={['operador']}><PanelOperador /></RutaProtegida>}
        />
        <Route
          path="/admin"
          element={<RutaProtegida roles={['administrador']}><PanelAdmin /></RutaProtegida>}
        />
        <Route
          path="/superadmin"
          element={<RutaProtegida roles={['superadmin']}><PanelSuperadmin /></RutaProtegida>}
        />

        {/* Rutas viejas */}
        <Route path="/cliente" element={<Navigate to="/app/mapa" replace />} />
        <Route path="/gestion" element={<Navigate to="/login" replace />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </BrowserRouter>
  )
}