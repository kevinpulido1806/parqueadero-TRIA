import { Link } from 'react-router-dom'

export default function HeaderPublico() {
  return (
    <header className="bg-white border-b border-gray-200">
      <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
        <Link to="/" className="text-2xl font-bold text-blue-700">TRIA</Link>
        <nav className="flex items-center gap-3">
          <Link to="/login" className="px-4 py-2 text-blue-700 font-medium rounded-lg hover:bg-blue-50">
            Iniciar sesión
          </Link>
          <Link to="/registro" className="px-4 py-2 bg-blue-700 text-white font-medium rounded-lg hover:bg-blue-800">
            Registrarse
          </Link>
        </nav>
      </div>
    </header>
  )
}