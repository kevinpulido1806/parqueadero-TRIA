# Plan de Pruebas y Criterios de Aceptación (QA) — TRIA
> **Responsable QA:** Joseph Steven Hernandez Bernal  
> **Entornos:** AWS Amplify (Frontend) + AWS CloudFront/EC2 (Backend) + Supabase + Mercado Pago Sandbox

---

## 1. Regla de Aprobación de Pull Requests (Criterio Go / No-Go)

Steven **NO debe aprobar el Pull Request de `testing` $\rightarrow$ `main`** si falla cualquiera de estos 4 bloqueadores críticos:
1. **Seguridad y Secretos:** Existe algún archivo `.env`, llave de Supabase, token de Mercado Pago o carpeta `venv/` / `__pycache__/` rastreada en el PR.
2. **Autenticación 2FA:** El sistema permite entrar a rutas privadas (`/app/mapa`, `/panel/parqueadero`, `/superadmin/usuarios`) sin validar el código TOTP de 6 dígitos o sin token JWT válido.
3. **Integridad de Cobros y Reservas:** El sistema permite reservar un parqueadero con `0` cupos disponibles, cobra mal la tarifa (debe ser $0 recargo en 1.ª reserva y +$2.000 COP desde la 2.ª), o marca una reserva como `Pagada` sin confirmación real de Mercado Pago.
4. **Caída en Producción:** Al desplegar en `testing`, algún endpoint devuelve error `500 Internal Server Error` o bloqueo `CORS` entre AWS Amplify y CloudFront.

---

## 2. Matriz de Casos de Prueba por Caso de Uso (20 CU)

### Módulo 1: Autenticación, Seguridad 2FA y Perfiles
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-01** | CU-01 | Registro de cliente nuevo con datos válidos vs. correo duplicado. | Crea usuario con contraseña encriptada; rechaza duplicados con alerta clara. | Guarda contraseña en texto plano o permite correos repetidos. | **Aprobado** |
| **CP-02** | CU-02 | Vinculación de código QR en Microsoft Authenticator. | El QR escanea sin error y genera códigos TOTP cada 30 segundos. | El QR no carga o el secreto no sincroniza con la app móvil. | **Aprobado** |
| **CP-03** | CU-03 | Login con clave correcta + código 2FA incorrecto o expirado. | Bloquea acceso (`HTTP 401`) y mantiene al usuario en `Verificar2FA.jsx`. | Deja entrar al dashboard con código erróneo o vacío. | **Aprobado** |
| **CP-04** | CU-03 | Enrutamiento por rol (`Cliente`, `Operador`, `Admin`, `Superadmin`). | Cada rol entra solo a su ruta y recibe redirección si intenta entrar a otra. | Un `Cliente` logra abrir `/panel/parqueadero` o `/superadmin/usuarios`. | *Pendiente roles* |
| **CP-05** | CU-04 | Registro y edición de vehículo (placa y tipo: carro/moto) del cliente. | Valida formato de placa y guarda vehículo asociado al `usuario_id`. | Permite placas vacías o duplica vehículos sin control. | *Pendiente* |

### Módulo 2: Mapa Interactivo y Reservas del Cliente
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-06** | CU-05 | Carga de marcadores en mapa Leaflet / OpenStreetMap. | Muestra todos los parqueaderos activos de Supabase con coordenadas reales. | Mapa en blanco, error de tiles o marcadores desfasados. | **Aprobado** |
| **CP-07** | CU-06 | Consulta de detalle, tarifas y cupos disponibles en tiempo real. | Refleja exactamente los cupos libres y tarifa por hora de la BD. | Muestra cupos disponibles cuando el parqueadero está lleno. | **Aprobado** |
| **CP-08** | CU-07 | Cálculo dinámico de tarifa: 1.ª reserva vs. 2.ª reserva. | 1.ª reserva cobra solo tarifa base; desde la 2.ª suma exactamente `+$2.000 COP`. | Cobra los $2.000 COP en la primera reserva o omite el cobro en la segunda. | *Pendiente regla* |
| **CP-09** | CU-08 | Consulta y filtrado en pestaña *Mis Reservas* (Próxima, Completada, Cancelada). | Filtra correctamente por fecha/estado y muestra resumen compacto en mapa. | Mezcla reservas de otros usuarios o no filtra por estado. | *En ajuste UI* |
| **CP-10** | CU-09 | Cancelación de reserva activa antes de la hora programada. | Cambia estado a `Cancelada` y libera inmediatamente el cupo en Supabase. | Deja el cupo bloqueado tras cancelar o permite cancelar reservas pasadas. | *Pendiente* |

### Módulo 3: Pasarela de Pagos (Mercado Pago) y Notificaciones
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-11** | CU-10 | Creación de preferencia y redirección a Checkout Pro (`init_point`). | Abre pasarela de Mercado Pago con el monto exacto calculado por el backend. | Error `500` al generar preferencia o monto alterado desde frontend. | **Aprobado** |
| **CP-12** | CU-11 | Pago aprobado en Sandbox y notificación automática al Webhook. | Webhook actualiza reserva a `Confirmada/Pagada` y redirige a `PagoResultado.jsx`. | El pago se aprueba en MP pero la reserva sigue `Pendiente` en Supabase. | *En validación* |
| **CP-13** | CU-11 | Pago rechazado o cancelado en Checkout Pro. | Retorna a `PagoResultado.jsx` mostrando estado rechazado sin descontar cupo. | Marca la reserva como pagada tras cancelar el pago en Mercado Pago. | **Aprobado** |
| **CP-14** | CU-12 | Envío de correo electrónico tras confirmar reserva/pago. | El usuario recibe el correo con los datos de su reserva en menos de 1 min. | Falla el envío SMTP o bloquea la respuesta de la API si hay demora. | **Aprobado** |

### Módulo 4: Operación en Sitio (Rol Operador)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-15** | CU-13 | Búsqueda de reserva activa por placa o código en panel operativo. | Encuentra reservas `Confirmadas` del día para ese parqueadero asignado. | Muestra reservas de otros parqueaderos o reservas sin pagar. | *Pendiente* |
| **CP-16** | CU-14 | Registro de ingreso físico del vehículo. | Registra hora exacta de entrada y cambia estado de reserva a `En curso`. | Permite registrar doble ingreso para una misma reserva. | *Pendiente* |
| **CP-17** | CU-15 | Registro de salida física del vehículo. | Registra hora de salida, cierra reserva como `Completada` y suma `+1` cupo libre. | No libera el cupo al dar salida al vehículo. | *Pendiente* |

### Módulo 5: Administración, IA y Gobernanza (Admin y Superadmin)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-18** | CU-16 | Actualización de tarifas y capacidad total de cupos por el Admin. | Actualiza valores en Supabase y se reflejan de inmediato en el mapa cliente. | Permite tarifas negativas o capacidad menor a los cupos ya ocupados. | *Pendiente* |
| **CP-19** | CU-17 | Visualización de métricas de ocupación e ingresos en Dashboard Admin. | Los totales coinciden con las reservas `Pagadas/Completadas` de su parqueadero. | Muestra ingresos de otros parqueaderos o suma reservas canceladas. | *Pendiente* |
| **CP-20** | CU-18 / 19 / 20 | Recomendación IA por hábitos + gestión de Admins/Parqueaderos por Superadmin. | IA sugiere parqueaderos según historial; Superadmin crea/asigna roles sin error. | Error de permisos o asignación cruzada de parqueaderos. | *Pendiente* |

