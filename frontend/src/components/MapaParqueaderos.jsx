import { useEffect } from 'react'
import { MapContainer, TileLayer, Marker, Tooltip, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { estadoCupos } from '../utils/reservas'

// Marcador redondo con una "P", del color según los cupos libres
function crearIcono(color, activo) {
  const tam = activo ? 44 : 34
  return L.divIcon({
    className: 'marcador-tria',
    html: `<div style="width:${tam}px;height:${tam}px;background:${color};border:3px solid #fff;border-radius:50%;box-shadow:0 2px 8px rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;color:#fff;font:700 ${activo ? 20 : 16}px Arial,sans-serif;">P</div>`,
    iconSize: [tam, tam],
    iconAnchor: [tam / 2, tam / 2],
  })
}

// Acerca el mapa al parqueadero elegido
function IrA({ parqueadero }) {
  const map = useMap()
  const id = parqueadero?.id
  useEffect(() => {
    if (parqueadero) {
      map.flyTo([parqueadero.lat, parqueadero.lng], Math.max(map.getZoom(), 15), { duration: 0.8 })
    }
    // solo cuando cambia el parqueadero elegido
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])
  return null
}

const LEYENDA = [
  { color: '#16a34a', texto: 'Disponible' },
  { color: '#d97706', texto: 'Pocos cupos' },
  { color: '#dc2626', texto: 'Lleno' },
]

export default function MapaParqueaderos({ parqueaderos, seleccionadoId, onSeleccionar }) {
  if (parqueaderos.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow h-[420px] flex items-center justify-center text-gray-500">
        No hay parqueaderos para mostrar.
      </div>
    )
  }

  const limites = L.latLngBounds(parqueaderos.map((p) => [p.lat, p.lng]))
  const seleccionado = parqueaderos.find((p) => p.id === seleccionadoId)

  return (
    <div className="bg-white rounded-xl shadow p-3">
      {/* relative z-0 evita que el mapa quede por encima de otros elementos */}
      <div className="relative z-0 overflow-hidden rounded-lg">
        <MapContainer
          bounds={limites}
          boundsOptions={{ padding: [50, 50] }}
          scrollWheelZoom={false}
          className="h-[420px] w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {parqueaderos.map((p) => (
            <Marker
              key={p.id}
              position={[p.lat, p.lng]}
              icon={crearIcono(estadoCupos(p).color, p.id === seleccionadoId)}
              eventHandlers={{ click: () => onSeleccionar(p.id) }}
            >
              <Tooltip direction="top" offset={[0, -20]}>{p.nombre}</Tooltip>
            </Marker>
          ))}
          <IrA parqueadero={seleccionado} />
        </MapContainer>
      </div>

      <div className="flex flex-wrap gap-4 mt-3 text-sm text-gray-600">
        {LEYENDA.map((l) => (
          <span key={l.texto} className="flex items-center gap-2">
            <span className="inline-block w-3 h-3 rounded-full" style={{ background: l.color }} />
            {l.texto}
          </span>
        ))}
      </div>
    </div>
  )
}