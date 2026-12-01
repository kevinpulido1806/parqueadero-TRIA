import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import Home from './pages/Home'
import Login from './pages/Login'
import Registro from './pages/Registro'
import Verificar2FA from './pages/Verificar2FA'
import RevincularAuth from './pages/RevincularAuth'
import ClienteDashboard from './pages/ClienteDashboard'
import HistorialReservas from './pages/HistorialReservas'
import Perfil from './pages/Perfil'
import PanelOperador from './pages/PanelOperador'
import PanelAdmin from './pages/PanelAdmin'
import PanelSuperadmin from './pages/PanelSuperadmin'
import PagoResultado from './pages/PagoResultado'
import ErrorBoundary from './components/ErrorBoundary'
import { obtenerSesion } from './services/api'
import { ROLES, normalizarRol, rutaPorRol } from './services/roles'

// Solo deja pasar a los roles indicados. Sin sesión va a /login; con otro rol, a SU pantalla.
function RutaProtegida({ roles, children }) {
  const sesion = obtenerSesion()
  if (!sesion?.token) return <Navigate to="/login" replace />
  const rol = normalizarRol(sesion.usuario?.rol)
  if (!roles.includes(rol)) return <Navigate to={rol ? rutaPorRol(rol) : '/login'} replace />
  return children
}

// Las rutas van dentro de un ErrorBoundary: si una pantalla falla se muestra el error
// (no queda en blanco). La key reinicia el aviso al cambiar de pantalla.
function Pantallas() {
  const { pathname } = useLocation()
  return (
    <ErrorBoundary key={pathname}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/registro" element={<Registro />} />
        <Route path="/verificar" element={<Verificar2FA modo="login" />} />
        <Route path="/verificar-registro" element={<Verificar2FA modo="registro" />} />
        <Route path="/revincular-2fa" element={<RevincularAuth />} />

        {/* Cliente */}
        <Route
          path="/app/mapa"
          element={<RutaProtegida roles={[ROLES.CLIENTE]}><ClienteDashboard /></RutaProtegida>}
        />
        <Route
          path="/app/historial"
          element={<RutaProtegida roles={[ROLES.CLIENTE]}><HistorialReservas /></RutaProtegida>}
        />
        <Route
          path="/app/perfil"
          element={<RutaProtegida roles={[ROLES.CLIENTE]}><Perfil /></RutaProtegida>}
        />
        <Route
          path="/pago/resultado"
          element={<RutaProtegida roles={[ROLES.CLIENTE]}><PagoResultado /></RutaProtegida>}
        />

        {/* Personal (el admin vuelve de pagar su suscripción a /admin?suscripcion=resultado) */}
        <Route
          path="/operador"
          element={<RutaProtegida roles={[ROLES.OPERADOR]}><PanelOperador /></RutaProtegida>}
        />
        <Route
          path="/admin"
          element={<RutaProtegida roles={[ROLES.ADMIN]}><PanelAdmin /></RutaProtegida>}
        />
        <Route
          path="/superadmin"
          element={<RutaProtegida roles={[ROLES.SUPERADMIN]}><PanelSuperadmin /></RutaProtegida>}
        />

        {/* Rutas viejas */}
        <Route path="/cliente" element={<Navigate to="/app/mapa" replace />} />
        <Route path="/gestion" element={<Navigate to="/login" replace />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </ErrorBoundary>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Pantallas />
    </BrowserRouter>
  )
}