#database.py: Establecer conexion base de datos supabase
import psycopg2 #conexion python a PostgresSQL
import os #Acceso variables entorno
from dotenv import load_dotenv #cargar variables entorno .env

load_dotenv()

#Funcion conectar con la base de datos
def obtener_conexion():

    try:
        conexion = psycopg2.connect(
            os.getenv("DATABASE_URL")

        )

        return conexion

    except Exception as error:
        print("Error conexion a la base de datos", error)
        return None