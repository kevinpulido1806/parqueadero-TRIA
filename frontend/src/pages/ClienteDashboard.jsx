import Navbar from '../components/Navbar'

export default function ClienteDashboard() {
  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="p-6 grid gap-4 md:grid-cols-3">
        <div className="bg-white p-6 rounded-xl shadow">
          <h2 className="font-bold mb-2">Mis vehículos</h2>
          <p className="text-gray-500">Aquí irá el registro de carros y motos (RF2.1).</p>
        </div>
        <div className="bg-white p-6 rounded-xl shadow">
          <h2 className="font-bold mb-2">Mapa de cupos</h2>
          <p className="text-gray-500">Aquí irá la disponibilidad en tiempo real (RF2.2).</p>
        </div>
        <div className="bg-white p-6 rounded-xl shadow">
          <h2 className="font-bold mb-2">Reservas</h2>
          <p className="text-gray-500">Aquí irá la creación de reservas (RF3.1).</p>
        </div>
      </main>
    </div>
  )
}