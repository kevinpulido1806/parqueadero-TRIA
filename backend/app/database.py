import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

def obtener_conexion():

    try:
        conexion = psycopg2.connect(
            os.getenv("DATABASE_URL")

        )

        return conexion

    except Exception as error:
        print("Error conexion a la base de datos", error)
        return None