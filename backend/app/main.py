#main.py: Poner a funcionar backend TRIA, condiciones para que el frontend se puede comunicar con el api
import os
import traceback #Errores detallados

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware #Cross mecanismo de seguridad para solicitudes, permite usar back y front
from fastapi.responses import JSONResponse #Respuestas http
from app.routers import (
    auth, parqueaderos, pagos, operador, admin, superadmin, facturas, usuarios, recomendaciones,
)
from app.utils import esquema
from app.utils.migraciones import aplicar_migraciones

#Creacion del fastAPI aplicacion principal
app = FastAPI(
    title="FAST API",
    description="Backend del sistema de parqueaderos TRIA",
    version="1.0.0"
)

#Al arrancar se aplican las columnas nuevas (subtotal/iva). Si falla, el backend igual arranca.
@app.on_event("startup")
def al_arrancar():
    aplicar_migraciones()

#Manejo errores http, CORSMiddleware:seguridad backend para controlar que webs o aplicaciones se comunican con la api
@app.middleware("http")
async def capturar_errores(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        print(f"Error no controlado en {request.method} {request.url.path}")
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"detail": "Error interno del servidor"})

#sitios web que se pueden comunicar con el backend
ORIGENES_PERMITIDOS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
] + [o.strip().rstrip("/") for o in (os.getenv("ORIGENES_EXTRA", "") + "," + os.getenv("FRONTEND_URL", "")).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,#Comunicacion de sitios web cuales pueden
    allow_credentials=True,#Permite solicitudes como cookies
    allow_methods=["*"],#Todos los metodos HTTP
    allow_headers=["*"],#Permitir encabezados
)

#Incluimos todas las rutas del proyecto
app.include_router(auth.router)
app.include_router(parqueaderos.router_parqueaderos)
app.include_router(parqueaderos.router_reservas)
app.include_router(pagos.router_pagos)
app.include_router(facturas.router_facturas)
app.include_router(usuarios.router_usuarios)
app.include_router(recomendaciones.router_recomendaciones)
app.include_router(operador.router_operador)
app.include_router(admin.router_admin)
app.include_router(superadmin.router_superadmin)

#Ruta comprobar que el backend funcione
@app.get("/")
def inicio():
    return {
        "mensaje": "Bienvenido al Backend de TRIA",
        "estado": "Funcionando correctamente"
    }

#Comprobar servidor responde
@app.get("/estado")
def estado():
    # "base_de_datos" muestra si la migracion quedo aplicada en la base a la que apunta este servidor
    # (todo debe estar en true antes de pasar a testing/main)
    return {
        "backend": "Activo",
        "proyecto": "TRIA",
        "base_de_datos": dict(esquema.COLUMNAS),
        "migracion_completa": all(esquema.COLUMNAS.values()),
    }