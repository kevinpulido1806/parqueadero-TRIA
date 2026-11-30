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

// 401 = el token venció o no es válido: se limpia la sesión y se vuelve al login.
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
// Si el servidor no responde, igual se borra la sesión local para no dejar al usuario adentro.
export async function cerrarSesionCompleta() {
  const token = obtenerSesion()?.token
  if (token) {
    try {
      await fetch(`${API_URL}/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    } catch {
      /* sin conexión: se cierra igual en el navegador */
    }
  }
  cerrarSesion()
}