import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts'

const COLORES = ['#1d4ed8', '#16a34a', '#d97706', '#dc2626', '#7c3aed', '#0891b2']

const corto = (iso) => (iso && iso.length === 10 ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : iso)
const cop = (v) => new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 }).format(v)

export function Tarjeta({ titulo, children }) {
  return (
    <div className="bg-white p-5 rounded-xl shadow">
      <h3 className="font-bold text-gray-900 mb-3">{titulo}</h3>
      {children}
    </div>
  )
}

export function Dato({ titulo, valor }) {
  return (
    <div className="bg-white p-5 rounded-xl shadow">
      <p className="text-sm text-gray-500">{titulo}</p>
      <p className="text-2xl font-bold text-blue-700">{valor}</p>
    </div>
  )
}

const Vacio = () => <p className="text-gray-500 text-sm py-10 text-center">Aún no hay datos para mostrar.</p>

// datos = [{ fecha, valor }]
export function LineaPorDia({ datos, moneda = false, nombre = 'Valor' }) {
  if (!datos?.some((d) => d.valor > 0)) return <Vacio />
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={datos} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="fecha" tickFormatter={corto} minTickGap={24} />
        <YAxis tickFormatter={moneda ? (v) => `${Math.round(v / 1000)}k` : undefined} allowDecimals={false} />
        <Tooltip labelFormatter={corto} formatter={(v) => [moneda ? cop(v) : v, nombre]} />
        <Line type="monotone" dataKey="valor" stroke="#1d4ed8" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}

// datos = [{ <claveX>, valor }]
export function Barras({ datos, claveX = 'nombre', moneda = false, nombre = 'Valor' }) {
  if (!datos?.some((d) => d.valor > 0)) return <Vacio />
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={datos} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey={claveX} />
        <YAxis tickFormatter={moneda ? (v) => `${Math.round(v / 1000)}k` : undefined} allowDecimals={false} />
        <Tooltip formatter={(v) => [moneda ? cop(v) : v, nombre]} />
        <Bar dataKey="valor" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

// Ocupación: [{ parqueadero, total, ocupados }]
export function BarrasOcupacion({ datos }) {
  if (!datos?.length) return <Vacio />
  const filas = datos.map((d) => ({ ...d, libres: Math.max(0, d.total - d.ocupados) }))
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={filas} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="parqueadero" />
        <YAxis allowDecimals={false} />
        <Tooltip />
        <Legend />
        <Bar dataKey="ocupados" name="Ocupados" stackId="a" fill="#dc2626" />
        <Bar dataKey="libres" name="Libres" stackId="a" fill="#16a34a" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

// datos = [{ nombre, valor }]
export function Torta({ datos }) {
  if (!datos?.some((d) => d.valor > 0)) return <Vacio />
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie data={datos} dataKey="valor" nameKey="nombre" outerRadius={90} label>
          {datos.map((_, i) => <Cell key={i} fill={COLORES[i % COLORES.length]} />)}
        </Pie>
        <Tooltip />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  )
}

// Ranking horizontal (nombres largos): datos = [{ nombre, valor }]
export function Ranking({ datos, moneda = false, nombre = 'Valor' }) {
  if (!datos?.some((d) => d.valor > 0)) return <Vacio />
  return (
    <ResponsiveContainer width="100%" height={Math.max(220, datos.length * 34)}>
      <BarChart data={datos} layout="vertical" margin={{ top: 5, right: 20, left: 10, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis type="number" tickFormatter={moneda ? (v) => `${Math.round(v / 1000)}k` : undefined} allowDecimals={false} />
        <YAxis type="category" dataKey="nombre" width={120} />
        <Tooltip formatter={(v) => [moneda ? cop(v) : v, nombre]} />
        <Bar dataKey="valor" fill="#1d4ed8" radius={[0, 4, 4, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}