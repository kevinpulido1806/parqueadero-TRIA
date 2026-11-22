import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import { campo, boton } from '../components/estilos'
import { solicitarRevinculacion, verificarCodigoRevinculacion, finalizarRevinculacion } from '../services/api'

// Recuperación del 2FA en 3 pasos:
//   1) correo + contraseña  -> enviamos un código al correo
//   2) código del correo    -> mostramos un QR nuevo
//   3) código del Authenticator nuevo -> el 2FA anterior queda reemplazado
export default function RevincularAuth() {
  const { state } = useLocation()
  const navigate = useNavigate()
  const [paso, setPaso] = useState('datos') // 'datos' | 'correo' | 'qr'
  const [correo, setCorreo] = useState(state?.correo || '')
  const [clave, setClave] = useState('')
  const [codigo, setCodigo] = useState('')
  const [qr, setQr] = useState(null)
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  const textos = {
    datos: ['Revincular 2FA', 'Confirma tu identidad y te enviaremos un código a tu correo.'],
    correo: ['Revisa tu correo', 'Escribe el código de 6 dígitos que enviamos a tu correo.'],
    qr: ['Vincula tu Authenticator', 'Escanea el QR con Microsoft Authenticator y escribe el código de 6 dígitos que te muestre.'],
  }[paso]

  const srcQr = qr ? (qr.startsWith('data:') ? qr : `data:image/png;base64,${qr}`) : null

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    setCargando(true)
    try {
      if (paso === 'datos') {
        await solicitarRevinculacion({ correo, clave })
        setPaso('correo')
      } else if (paso === 'correo') {
        const r = await verificarCodigoRevinculacion({ correo, clave, codigo })
        setQr(r.qr)
        setCodigo('')
        setPaso('qr')
      } else {
        await finalizarRevinculacion({ correo, clave, codigo })
        navigate('/login', { state: { mensaje: 'Authenticator revinculado. Ya puedes iniciar sesión.' } })
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <TarjetaAuth titulo={textos[0]} subtitulo={textos[1]}>
      {paso === 'qr' && srcQr && (
        <div className="mb-6 text-center">
          <img src={srcQr} alt="Código QR" className="mx-auto w-48 h-48" />
          <p className="text-xs text-gray-500 mt-2">Si ya tenías TRIA en la app, borra la entrada anterior.</p>
        </div>
      )}

      <form onSubmit={enviar} className="space-y-4">
        {paso === 'datos' ? (
          <>
            <input className={campo} type="email" placeholder="Correo electrónico"
              value={correo} onChange={(e) => setCorreo(e.target.value)} required />
            <input className={campo} type="password" placeholder="Contraseña"
              value={clave} onChange={(e) => setClave(e.target.value)} required />
          </>
        ) : (
          <input
            className={`${campo} text-center text-2xl tracking-widest`}
            inputMode="numeric"
            maxLength={6}
            placeholder="000000"
            value={codigo}
            onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))}
            autoFocus
          />
        )}
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button className={boton} disabled={cargando || (paso !== 'datos' && codigo.length !== 6)}>
          {cargando ? 'Verificando...' : paso === 'datos' ? 'Enviar código a mi correo' : paso === 'correo' ? 'Verificar código' : 'Revincular'}
        </button>
      </form>

      <p className="text-center text-sm text-gray-500 mt-6">
        <Link to="/login" className="text-blue-700 font-medium">Volver a iniciar sesión</Link>
      </p>
    </TarjetaAuth>
  )
}