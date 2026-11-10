import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth

app = FastAPI(
    title="FAST API",
    description="Backend del sistema de parqueaderos TRIA",
    version="1.0.0"
)

# Paginas que pueden hablar con este backend.
# En Render, variable ORIGENES_PERMITIDOS con el dominio de Vercel
# (con https:// y sin "/" al final). Varios dominios se separan con coma.
extra = [
    o.strip().rstrip("/")
    for o in os.getenv("ORIGENES_PERMITIDOS", "").split(",")
    if o.strip()
]
ORIGENES_PERMITIDOS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    *extra,
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)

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