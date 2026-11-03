const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const USAR_MOCK = false // cambiar a false cuando el backend esté listo

const pausa = (ms) => new Promise((r) => setTimeout(r, ms))

export async function registrar(datos) {
  if (USAR_MOCK) {
    await pausa(500)
    return { mensaje: 'Usuario creado', qr: null }
  }
  const res = await fetch(`${API_URL}/auth/registrar`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  })
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'No se pudo registrar')
  return res.json() // se espera { qr: "<imagen en base64>" }
}

export async function confirmar2fa({ correo, clave, codigo }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    return { mensaje: 'Autenticador confirmado' }
  }
  const res = await fetch(`${API_URL}/auth/confirmar-2fa`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ correo, clave, codigo }),
  })
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'No se pudo confirmar el código')
  return res.json()
}

export async function iniciarSesion({ correo, clave, codigo }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    // Para probar roles: usa un correo con "admin" u "operador"
    let rol = 'cliente'
    if (correo.includes('admin')) rol = 'administrador'
    else if (correo.includes('operador')) rol = 'operador'
    return { token: 'demo', usuario: { nombre: correo.split('@')[0], correo, rol } }
  }
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ correo, clave, codigo }),
  })
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'Credenciales o código incorrectos')
  return res.json() // se espera { token, usuario: { nombre, correo, rol } }
}

export const guardarSesion = (s) => localStorage.setItem('sesion', JSON.stringify(s))
export const obtenerSesion = () => JSON.parse(localStorage.getItem('sesion') || 'null')
export const cerrarSesion = () => localStorage.removeItem('sesion')