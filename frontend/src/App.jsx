import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './pages/Home'
import Login from './pages/Login'
import Registro from './pages/Registro'
import Verificar2FA from './pages/Verificar2FA'
import ClienteDashboard from './pages/ClienteDashboard'
import PanelGestion from './pages/PanelGestion'
import PagoResultado from './pages/PagoResultado'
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
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/registro" element={<Registro />} />
        <Route path="/verificar" element={<Verificar2FA modo="login" />} />
        <Route path="/verificar-registro" element={<Verificar2FA modo="registro" />} />
        <Route
          path="/cliente"
          element={<RutaProtegida roles={['cliente']}><ClienteDashboard /></RutaProtegida>}
        />
        <Route
          path="/gestion"
          element={<RutaProtegida roles={['operador', 'administrador']}><PanelGestion /></RutaProtegida>}
        />
        <Route
          path="/pago/resultado"
          element={<RutaProtegida roles={['cliente']}><PagoResultado /></RutaProtegida>}
        />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </BrowserRouter>
  )
}