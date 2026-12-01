import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'

// Casilla "No soy un robot" (Google reCAPTCHA v2).
// El token que entrega se manda al backend, que es quien lo valida (utils/captcha.py).
//
// Variable de entorno del frontend (Amplify / .env de Vite):
//   VITE_RECAPTCHA_SITE_KEY=tu_site_key
// Llave de prueba de Google (siempre pasa): 6LeIxAcTAAAAAJcZVRqyHh71UOIEGNQ_MXjiZKhI
//
// Uso:
//   const captchaRef = useRef(null)
//   <Captcha ref={captchaRef} onCambio={setTokenCaptcha} />
//   captchaRef.current.reiniciar()   // después de un error: el token sirve una sola vez
const SITE_KEY = import.meta.env.VITE_RECAPTCHA_SITE_KEY

let promesaScript = null

function cargarScript() {
  if (window.grecaptcha?.render) return Promise.resolve(window.grecaptcha)
  if (promesaScript) return promesaScript
  promesaScript = new Promise((resolve, reject) => {
    window.__triaCaptchaListo = () => resolve(window.grecaptcha)
    const script = document.createElement('script')
    script.src = 'https://www.google.com/recaptcha/api.js?onload=__triaCaptchaListo&render=explicit&hl=es'
    script.async = true
    script.defer = true
    script.onerror = () => {
      promesaScript = null
      reject(new Error('No se pudo cargar el CAPTCHA. Revisa tu conexión y recarga la página.'))
    }
    document.head.appendChild(script)
  })
  return promesaScript
}

const Captcha = forwardRef(function Captcha({ onCambio }, ref) {
  const contenedor = useRef(null)
  const widget = useRef(null)
  const alCambiar = useRef(onCambio)
  const [error, setError] = useState(SITE_KEY ? '' : 'Falta configurar VITE_RECAPTCHA_SITE_KEY en el frontend.')

  alCambiar.current = onCambio

  useImperativeHandle(ref, () => ({
    reiniciar() {
      if (widget.current !== null) window.grecaptcha?.reset(widget.current)
      alCambiar.current?.('')
    },
  }))

  useEffect(() => {
    if (!SITE_KEY) return undefined
    let vivo = true
    cargarScript()
      .then((g) => {
        if (!vivo || !contenedor.current || widget.current !== null) return
        widget.current = g.render(contenedor.current, {
          sitekey: SITE_KEY,
          callback: (token) => alCambiar.current?.(token),
          'expired-callback': () => alCambiar.current?.(''),
          'error-callback': () => alCambiar.current?.(''),
        })
      })
      .catch((err) => vivo && setError(err.message))
    return () => { vivo = false }
  }, [])

  return (
    <div className="flex flex-col items-center gap-2">
      <div ref={contenedor} />
      {error && <p className="text-amber-800 text-xs bg-amber-50 p-2 rounded-lg text-center">{error}</p>}
    </div>
  )
})

export default Captcha