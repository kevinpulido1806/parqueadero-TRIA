import { Link } from 'react-router-dom'
import HeaderPublico from '../components/HeaderPublico'

const servicios = [
  { titulo: 'Reserva tu cupo', texto: 'Elige fecha y hora, y asegura tu espacio antes de llegar.' },
  { titulo: 'Disponibilidad en tiempo real', texto: 'Consulta qué cupos están libres, ocupados o reservados.' },
  { titulo: 'Cobro y factura automáticos', texto: 'Calculamos la tarifa según el tiempo y te enviamos la factura en PDF a tu correo.' },
]

const equipo = [
  { nombre: 'Sebastian Alberto Vargas Rico', rol: 'Gestión de requerimientos' },
  { nombre: 'Kevin Peña Pulido', rol: 'Desarrollo backend' },
  { nombre: 'Juan Sebastian Adarme Isaza', rol: 'Desarrollo frontend' },
  { nombre: 'Joseph Steven Hernandez Bernal', rol: 'Pruebas y calidad (QA)' },
]

export default function Home() {
  return (
    <div className="min-h-screen bg-gray-50">
      <HeaderPublico />

      {/* Portada: usa la misma imagen de fondo del login (public/fondo-parqueadero.jpg) */}
      <section
        className="relative bg-blue-900 bg-cover bg-center text-white"
        style={{ backgroundImage: "url('/fondo-parqueadero.jpg')" }}
      >
        <div className="absolute inset-0 bg-blue-900/70" />
        <div className="relative max-w-6xl mx-auto px-6 py-24 text-center">
          <h1 className="text-4xl md:text-5xl font-bold">Bienvenido a TRIA</h1>
          <p className="mt-4 text-lg text-blue-100 max-w-2xl mx-auto">
            El sistema inteligente que hace más fácil estacionar: reserva, entra, paga y recibe tu factura sin filas ni papeles.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Link to="/registro" className="bg-white text-blue-700 font-medium px-6 py-3 rounded-lg hover:bg-blue-50">
              Crear mi cuenta
            </Link>
            <Link to="/login" className="border border-white px-6 py-3 rounded-lg hover:bg-white/10">
              Iniciar sesión
            </Link>
          </div>
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-6 py-16">
        <h2 className="text-3xl font-bold text-gray-900 text-center">¿Quiénes somos?</h2>
        <p className="mt-4 text-gray-600 text-center max-w-3xl mx-auto">
          Somos un equipo de estudiantes que creó TRIA para que administrar un parqueadero sea simple y seguro:
          los clientes reservan y consultan cupos, los operadores registran entradas y salidas, y los administradores
          ven métricas para tomar mejores decisiones. Tu cuenta está protegida con verificación en dos pasos.
        </p>
      </section>

      <section className="max-w-6xl mx-auto px-6 pb-16 grid gap-6 md:grid-cols-3">
        {servicios.map((s) => (
          <div key={s.titulo} className="bg-white p-6 rounded-xl shadow">
            <h3 className="font-bold text-lg text-blue-700">{s.titulo}</h3>
            <p className="mt-2 text-gray-600">{s.texto}</p>
          </div>
        ))}
      </section>

      <section className="bg-white">
        <div className="max-w-6xl mx-auto px-6 py-16">
          <h2 className="text-3xl font-bold text-gray-900 text-center">Nuestro equipo</h2>
          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {equipo.map((p) => (
              <div key={p.nombre} className="text-center p-4">
                <div className="w-16 h-16 rounded-full bg-blue-100 text-blue-700 font-bold text-xl flex items-center justify-center mx-auto">
                  {p.nombre.charAt(0)}
                </div>
                <p className="mt-3 font-medium text-gray-900">{p.nombre}</p>
                <p className="text-sm text-gray-500">{p.rol}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="text-center text-gray-500 text-sm py-6">
        © 2026 TRIA - Sistema Inteligente de Gestión de Parqueaderos
      </footer>
    </div>
  )
}