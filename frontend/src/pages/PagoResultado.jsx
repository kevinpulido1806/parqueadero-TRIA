import { Link, useSearchParams } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function PagoResultado() {
const [params] = useSearchParams()
const estado = params.get('status') || params.get('collection_status')

let titulo = 'No pudimos confirmar tu pago'
let detalle = 'Puedes intentarlo de nuevo desde "Mis reservas".'
let color = 'text-red-700'

if (estado === 'approved') {
    titulo = '¡Pago recibido!'
    detalle = 'Estamos confirmando tu reserva. En unos segundos aparecerá como pagada en "Mis reservas".'
    color = 'text-green-700'
} else if (estado === 'pending' || estado === 'in_process') {
    titulo = 'Tu pago está pendiente'
    detalle = 'Cuando Mercado Pago lo apruebe, tu reserva quedará confirmada automáticamente.'
    color = 'text-yellow-700'
}

return (
    <div className="min-h-screen bg-gray-100">
    <Navbar />
    <main className="max-w-xl mx-auto p-6">
        <div className="bg-white p-8 rounded-xl shadow text-center space-y-4">
        <h1 className={`text-2xl font-bold ${color}`}>{titulo}</h1>
        <p className="text-gray-600">{detalle}</p>
        <Link
            to="/app/mapa"
            className="inline-block bg-blue-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-800"
        >
            Ir a mis reservas
        </Link>
        </div>
    </main>
    </div>
)
}