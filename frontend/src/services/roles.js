
// Roles oficiales que maneja TRIA.

export const ROLES = {
  CLIENTE: 'cliente',
  OPERADOR: 'operador',
  ADMIN: 'administrador',
  SUPERADMIN: 'superadmin',
}

// Cada rol tiene su propia página de inicio.
export const RUTAS_POR_ROL = {
  cliente: '/app/mapa',
  operador: '/operador',
  administrador: '/admin',
  superadmin: '/superadmin',
}

// Convierte los nombres que vienen de Supabase
// a un formato único para el frontend.
export function normalizarRol(rol = '') {
  const valor = String(rol).trim().toLowerCase().replace(/[\s-]+/g, '_')

  if (valor === 'admin' || valor === 'administrador') {
    return ROLES.ADMIN
  }

  if (
    valor === 'super_admin' ||
    valor === 'superadmin' ||
    valor === 'super_administrador'
  ) {
    return ROLES.SUPERADMIN
  }

  if (valor === 'operador') {
    return ROLES.OPERADOR
  }

  if (valor === 'cliente') {
    return ROLES.CLIENTE
  }

  return ''
}

// Devuelve la página correspondiente al rol.
export function rutaPorRol(rol) {
  const rolNormalizado = normalizarRol(rol)
  return RUTAS_POR_ROL[rolNormalizado] || '/login'
}

// Nombre que podemos mostrar en la interfaz.
export function nombreDelRol(rol) {
  const rolNormalizado = normalizarRol(rol)

  const nombres = {
    cliente: 'Cliente',
    operador: 'Operador',
    administrador: 'Administrador',
    superadmin: 'Superadministrador',
  }

  return nombres[rolNormalizado] || 'Usuario'
}
