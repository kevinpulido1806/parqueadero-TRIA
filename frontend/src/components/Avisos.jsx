// Mensajes de éxito / error que se pueden cerrar
export default function Avisos({ aviso, error, onCerrar }) {
  if (!aviso && !error) return null
  const ok = !error
  return (
    <div
      className={`p-4 rounded-lg flex justify-between gap-3 ${
        ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'
      }`}
    >
      <span>{error || aviso}</span>
      <button onClick={onCerrar} className="font-bold" aria-label="Cerrar mensaje">×</button>
    </div>
  )
}