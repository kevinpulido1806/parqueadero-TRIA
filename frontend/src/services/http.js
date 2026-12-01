import { obtenerSesion, cerrarSesion } from './api'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function textoError(cuerpo, mensajeError, status) {
  const d = cuerpo?.detail
  const texto = Array.isArray(d) ? d.map((e) => e.msg).join('. ') : d
  if (texto) return texto
  // Sin mensaje del backend (ej. una página de error de CloudFront/proxy): se agrega el código
  // para poder saber qué pasó.
  return status ? `${mensajeError} (código ${status})` : mensajeError
}

// 401 = el token venció, se cerró sesión (logout) o la cuenta se desactivó: se limpia la sesión y se
// vuelve al login. Un 403 NO cierra la sesión: significa "no tienes permiso para esto" (ej. un rol
// distinto o un admin en mora que solo puede pagar), y la pantalla muestra el mensaje.
// (El login no pasa por aquí, así que una clave incorrecta no dispara esto.)
function sesionVencida(status) {
  if (status === 401 && obtenerSesion()) {
    cerrarSesion()
    window.location.assign('/login')
  }
}

// Llamada JSON con el token de la sesión
export async function llamar(ruta, opciones = {}, mensajeError = 'Ocurrió un error, intenta de nuevo') {
  const token = obtenerSesion()?.token
  let res
  try {
    res = await fetch(`${API_URL}${ruta}`, {
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      ...opciones,
    })
  } catch {
    throw new Error('No se pudo conectar con el servidor. Intenta de nuevo en un momento.')
  }
  const cuerpo = await res.json().catch(() => ({}))
  if (!res.ok) {
    sesionVencida(res.status)
    throw Object.assign(new Error(textoError(cuerpo, mensajeError, res.status)), { status: res.status })
  }
  return cuerpo
}

export const enviar = (ruta, metodo, datos, mensajeError) =>
  llamar(ruta, { method: metodo, ...(datos !== undefined ? { body: JSON.stringify(datos) } : {}) }, mensajeError)

// Descarga un archivo protegido (el token va en la cabecera, no en la URL)
export async function descargar(ruta, nombreArchivo, mensajeError = 'No se pudo descargar el archivo') {
  const token = obtenerSesion()?.token
  let res
  try {
    res = await fetch(`${API_URL}${ruta}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  } catch {
    throw new Error('No se pudo conectar con el servidor. Intenta de nuevo en un momento.')
  }
  if (!res.ok) {
    const cuerpo = await res.json().catch(() => ({}))
    sesionVencida(res.status)
    throw Object.assign(new Error(textoError(cuerpo, mensajeError, res.status)), { status: res.status })
  }
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = nombreArchivo
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

// CU-04: cierra la sesión también en el servidor (invalida el JWT) y luego limpia el navegador.
// La sesión local se borra SIEMPRE (quien pulsa "Salir" debe quedar afuera), pero se devuelve si el
// servidor confirmó la revocación, para avisarle al usuario cuando no fue así.
// Devuelve true = token revocado (o ya no era válido: 401), false = el servidor no lo confirmó.
export async function cerrarSesionCompleta() {
  const token = obtenerSesion()?.token
  let revocada = !token
  if (token) {
    try {
      const res = await fetch(`${API_URL}/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      revocada = res.ok || res.status === 401
    } catch {
      revocada = false // sin conexión con el servidor
    }
  }
  cerrarSesion()
  return revocada
}