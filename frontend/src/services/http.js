import { obtenerSesion } from './api'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function textoError(cuerpo, mensajeError) {
  const d = cuerpo?.detail
  return (Array.isArray(d) ? d.map((e) => e.msg).join('. ') : d) || mensajeError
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
    if (!res.ok) throw Object.assign(new Error(textoError(cuerpo, mensajeError)), { status: res.status })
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
    throw new Error(textoError(cuerpo, mensajeError))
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