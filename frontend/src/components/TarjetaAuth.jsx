import HeaderPublico from './HeaderPublico'

// Estructura común de Login, Registro y Verificación: header + fondo + tarjeta blanca.
// La imagen de fondo debe estar en frontend/public/fondo-parqueadero.jpg
// (si no existe, se ve un fondo gris oscuro).
export default function TarjetaAuth({ titulo, subtitulo, children }) {
  return (
    <div
      className="relative min-h-screen bg-gray-800 bg-cover bg-center bg-no-repeat"
      style={{ backgroundImage: "url('/fondo-parqueadero.jpg')" }}
    >
      <div className="absolute inset-0 bg-black/45" />
      <div className="relative flex min-h-screen flex-col">
        <HeaderPublico />
        <main className="flex flex-1 items-center justify-center p-6">
          <div className="w-full max-w-md rounded-2xl bg-white p-8 shadow-lg">
            <h1 className="text-center text-2xl font-bold text-gray-900">{titulo}</h1>
            <p className="mb-6 mt-2 text-center text-gray-500">{subtitulo}</p>
            {children}
          </div>
        </main>
      </div>
    </div>
  )
}