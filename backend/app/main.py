import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, parqueaderos, pagos, operador, admin, superadmin, facturas, usuarios

app = FastAPI(
    title="FAST API",
    description="Backend del sistema de parqueaderos TRIA",
    version="1.0.0"
)

ORIGENES_PERMITIDOS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
] + [o.strip().rstrip("/") for o in (os.getenv("ORIGENES_EXTRA", "") + "," + os.getenv("FRONTEND_URL", "")).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(parqueaderos.router_parqueaderos)
app.include_router(parqueaderos.router_reservas)
app.include_router(pagos.router_pagos)
app.include_router(facturas.router_facturas)
app.include_router(usuarios.router_usuarios)
app.include_router(operador.router_operador)
app.include_router(admin.router_admin)
app.include_router(superadmin.router_superadmin)

@app.get("/")
def inicio():
    return {
        "mensaje": "Bienvenido al Backend de TRIA",
        "estado": "Funcionando correctamente"
    }

@app.get("/estado")
def estado():
    return {
        "backend": "Activo",
        "proyecto": "TRIA"
    }