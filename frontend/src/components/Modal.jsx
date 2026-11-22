import { useEffect, useState } from 'react'

// Ventana de confirmación. Si pasas `exigirTexto` (ej. "ELIMINAR"), el botón se activa
// solo cuando la persona lo escribe: pensado para acciones que no se pueden deshacer.
export default function ModalConfirmar({
  titulo, children, textoConfirmar = 'Confirmar', peligro = false,
  exigirTexto = '', cargando = false, onConfirmar, onCancelar,
}) {
  const [escrito, setEscrito] = useState('')

  useEffect(() => {
    const alTeclear = (e) => e.key === 'Escape' && !cargando && onCancelar()
    window.addEventListener('keydown', alTeclear)
    return () => window.removeEventListener('keydown', alTeclear)
  }, [cargando, onCancelar])

  const habilitado = !cargando && (!exigirTexto || escrito.trim() === exigirTexto)

  return (
    <div className="fixed inset-0 z-[2000] bg-black/50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={titulo}>
      <div className="bg-white rounded-2xl p-6 max-w-md w-full space-y-4 shadow-xl">
        <h2 className={`text-xl font-bold ${peligro ? 'text-red-700' : 'text-gray-900'}`}>{titulo}</h2>
        <div className="text-gray-600 text-sm space-y-2">{children}</div>
        {exigirTexto && (
          <label className="block text-sm text-gray-700">
            Para continuar escribe <b>{exigirTexto}</b>
            <input
              className="mt-1 w-full border border-gray-300 p-2 rounded-lg focus:outline-none focus:ring-2 focus:ring-red-400"
              value={escrito}
              onChange={(e) => setEscrito(e.target.value)}
              autoFocus
            />
          </label>
        )}
        <div className="flex gap-3 justify-end pt-2">
          <button onClick={onCancelar} disabled={cargando} className="px-4 py-2 rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-50">
            Cancelar
          </button>
          <button
            onClick={onConfirmar}
            disabled={!habilitado}
            className={`px-4 py-2 rounded-lg text-white font-medium disabled:opacity-40 ${peligro ? 'bg-red-600 hover:bg-red-700' : 'bg-blue-700 hover:bg-blue-800'}`}
          >
            {cargando ? 'Procesando…' : textoConfirmar}
          </button>
        </div>
      </div>
    </div>
  )
}