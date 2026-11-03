from pydantic import BaseModel
from typing import Optional

class Usuario(BaseModel):
    id_usuario: Optional[str] = None
    id_microsoft: Optional[str] = None
    nombre: str
    correo: str
    rol: str = "cliente"
    punto_fidelidad: int = 0
    contador_cancelaciones: int = 0