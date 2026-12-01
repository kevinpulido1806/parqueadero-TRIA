import { Component } from 'react'

// Si una pantalla falla al dibujarse, en vez de quedarse en blanco muestra el error
// y deja salir o recargar. Así nunca más queda una pantalla vacía sin explicación.
export default class ErrorBoundary extends Component {
state = { error: null }

static getDerivedStateFromError(error) {
    return { error }
}

componentDidCatch(error, info) {
    console.error('Error al mostrar la pantalla:', error, info?.componentStack)
}

salir = () => {
    try { localStorage.removeItem('sesion') } catch { /* sin almacenamiento */ }
    window.location.assign('/login')
}

render() {
    if (!this.state.error) return this.props.children
    return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center p-6">
        <div className="bg-white rounded-2xl shadow p-8 max-w-lg w-full space-y-4 text-center">
        <h1 className="text-2xl font-bold text-red-700">Algo salió mal en esta pantalla</h1>
        <p className="text-gray-600">
            Ocurrió un error inesperado. Puedes recargar la página o volver a iniciar sesión.
        </p>
        <pre className="text-left text-xs bg-red-50 text-red-800 p-3 rounded-lg overflow-x-auto whitespace-pre-wrap">
            {String(this.state.error?.message || this.state.error)}
        </pre>
        <div className="flex gap-3 justify-center">
            <button
            onClick={() => window.location.reload()}
            className="bg-blue-700 text-white px-5 py-2 rounded-lg font-medium hover:bg-blue-800"
            >
            Recargar
            </button>
            <button
            onClick={this.salir}
            className="border border-blue-700 text-blue-700 px-5 py-2 rounded-lg font-medium hover:bg-blue-50"
            >
            Cerrar sesión
            </button>
        </div>
        </div>
    </div>
    )
}
}