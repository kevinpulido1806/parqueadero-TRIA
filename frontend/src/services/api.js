const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const USAR_MOCK = false // true = datos de mentira, false = backend real

const pausa = (ms) => new Promise((r) => setTimeout(r, ms))

// El rol puede venir de la base de datos con mayúsculas o abreviado ("Admin")
function normalizarRol(rol = '') {
  const r = String(rol).trim().toLowerCase()
  return r === 'admin' ? 'administrador' : r
}
// A dónde va cada rol después del 2FA
const RUTAS_POR_ROL = {
  cliente: '/app/mapa',
  operador: '/operador',
  administrador: '/admin',
  superadmin: '/superadmin',
}
export const rutaPorRol = (rol) => RUTAS_POR_ROL[normalizarRol(rol)] || '/login'
async function post(ruta, datos, mensajeError) {
  let res
  try {
    res = await fetch(`${API_URL}${ruta}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(datos),
    })
  } catch {
    throw new Error('No se pudo conectar con el servidor. Intenta de nuevo en un momento.')
  }
  const cuerpo = await res.json().catch(() => ({}))
  if (!res.ok) {
    const d = cuerpo.detail
    const texto = Array.isArray(d) ? d.map((e) => e.msg).join('. ') : d
    throw new Error(texto || mensajeError)
  }
  return cuerpo
}

export async function registrar(datos) {
  if (USAR_MOCK) {
    await pausa(500)
    return { mensaje: 'Usuario creado', qr: null }
  }
  return post('/auth/registrar', datos, 'No se pudo registrar') // devuelve { qr, ... }
}

// Paso 2 del registro: verifica el código del correo. El backend devuelve { qr }
// y todavía NO guarda el usuario en la base de datos.
export async function confirmar2fa({ correo, clave, codigo }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    return {
      mensaje: 'Correo verificado',
      qr: 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
    }
  }
  return post('/auth/confirmar-2fa', { correo, clave, codigo }, 'No se pudo confirmar el código')
}

// Paso 3 del registro: código de Microsoft Authenticator. Aquí el backend crea el usuario.
export async function confirmarAutenticador({ correo, clave, codigo }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    return { mensaje: 'Cuenta creada. Ya puedes iniciar sesion' }
  }
  return post('/auth/confirmar-autenticador', { correo, clave, codigo }, 'No se pudo confirmar el código')
}

// Paso 1 del login: valida correo y clave. Si es una cuenta antigua sin vincular, devuelve { qr }.
export async function pedirAcceso({ correo, clave }) {
  if (USAR_MOCK) {
    await pausa(300)
    return { requiere_codigo: true, qr: null }
  }
  return post('/auth/login', { correo, clave }, 'Correo o contraseña incorrectos')
}

export async function iniciarSesion({ correo, clave, codigo }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    // Para probar roles: usa un correo con "admin" u "operador"
    let rol = 'cliente'
        if (correo.includes('super')) rol = 'superadmin'
    else if (correo.includes('admin')) rol = 'administrador'
    else if (correo.includes('operador')) rol = 'operador'
    return { token: 'demo', usuario: { nombre: correo.split('@')[0], correo, rol } }
  }
  const datos = await post('/auth/login', { correo, clave, codigo }, 'Credenciales o código incorrectos')
  return { ...datos, usuario: { ...datos.usuario, rol: normalizarRol(datos.usuario.rol) } }
}

export const guardarSesion = (s) => localStorage.setItem('sesion', JSON.stringify(s))
export const obtenerSesion = () => JSON.parse(localStorage.getItem('sesion') || 'null')
export const cerrarSesion = () => localStorage.removeItem('sesion')