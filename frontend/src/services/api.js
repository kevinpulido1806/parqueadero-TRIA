import { normalizarRol, rutaPorRol } from './roles'

export { rutaPorRol } // lo siguen importando otras pantallas desde aquí

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const USAR_MOCK = false // true = datos de mentira, false = backend real

const pausa = (ms) => new Promise((r) => setTimeout(r, ms))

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
    throw Object.assign(new Error(texto || mensajeError), { status: res.status })
  }
  return cuerpo
}

// Paso 1 del registro. `captcha` es el token de Google reCAPTCHA: el backend lo valida.
export async function registrar({ nombre, correo, clave, captcha }) {
  if (USAR_MOCK) {
    await pausa(500)
    return { mensaje: 'Usuario creado', qr: null }
  }
  return post('/auth/registrar', { nombre, correo, clave, captcha }, 'No se pudo registrar')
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

// Paso 1 del login: CAPTCHA + correo + clave. Devuelve { requiere_codigo, desafio, qr? }.
// El `desafio` es obligatorio en el paso 2 (así nadie se salta el CAPTCHA).
export async function pedirAcceso({ correo, clave, captcha }) {
  if (USAR_MOCK) {
    await pausa(300)
    return { requiere_codigo: true, desafio: 'demo', qr: null }
  }
  return post('/auth/login', { correo, clave, captcha }, 'Correo o contraseña incorrectos')
}

// Paso 2 del login: código TOTP de 6 dígitos + desafío del paso 1. Devuelve { token, usuario }
export async function iniciarSesion({ correo, clave, codigo, desafio }) {
  if (USAR_MOCK) {
    await pausa(500)
    if (codigo.length !== 6) throw new Error('El código debe tener 6 dígitos')
    // Para probar roles: usa un correo con "super", "admin" u "operador"
    let rol = 'cliente'
    if (correo.includes('super')) rol = 'superadmin'
    else if (correo.includes('admin')) rol = 'administrador'
    else if (correo.includes('operador')) rol = 'operador'
    return { token: 'demo', usuario: { nombre: correo.split('@')[0], correo, rol } }
  }
  const datos = await post('/auth/login', { correo, clave, codigo, desafio }, 'Credenciales o código incorrectos')
  const rol = normalizarRol(datos.usuario?.rol)
  if (!rol) throw new Error('Tu cuenta no tiene un rol válido. Habla con el administrador.')
  return { ...datos, usuario: { ...datos.usuario, rol } }
}

// ---------- Revincular 2FA (perdió el acceso a su Authenticator) ----------
// 1) correo + clave -> el backend envía un código al correo
export const solicitarRevinculacion = ({ correo, clave }) =>
  post('/auth/revincular-2fa/solicitar', { correo, clave }, 'No se pudo iniciar la revinculación')
// 2) código del correo -> el backend devuelve el QR nuevo ({ qr })
export const verificarCodigoRevinculacion = ({ correo, clave, codigo }) =>
  post('/auth/revincular-2fa/verificar-codigo', { correo, clave, codigo }, 'No se pudo verificar el código')
// 3) código del Authenticator nuevo -> el backend reemplaza el 2FA anterior
export const finalizarRevinculacion = ({ correo, clave, codigo }) =>
  post('/auth/revincular-2fa/finalizar', { correo, clave, codigo }, 'No se pudo revincular el autenticador')

export const guardarSesion = (s) => localStorage.setItem('sesion', JSON.stringify(s))
// Si el dato guardado está dañado, se descarta en vez de romper toda la aplicación (pantalla en blanco)
export const obtenerSesion = () => {
  try {
    return JSON.parse(localStorage.getItem('sesion') || 'null')
  } catch {
    localStorage.removeItem('sesion')
    return null
  }
}
export const cerrarSesion = () => localStorage.removeItem('sesion')