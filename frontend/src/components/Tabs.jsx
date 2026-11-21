// Pestañas simples. tabs = [{ id, titulo }]
export default function Tabs({ tabs, activa, onCambiar }) {
  return (
    <div className="flex gap-1 border-b border-gray-300 overflow-x-auto" role="tablist">
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          aria-selected={activa === t.id}
          onClick={() => onCambiar(t.id)}
          className={`px-4 py-2 whitespace-nowrap font-medium border-b-2 -mb-px ${
            activa === t.id
              ? 'border-blue-700 text-blue-700'
              : 'border-transparent text-gray-500 hover:text-gray-800'
          }`}
        >
          {t.titulo}
        </button>
      ))}
    </div>
  )
}