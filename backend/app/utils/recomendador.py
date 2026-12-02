#recomendador.py: algoritmo IA de TRIA. Recomienda parqueaderos segun los habitos del conductor.
import math
from collections import Counter, defaultdict #Counter: Cuantas veces aparece algo

from app.utils.tarifas import liquidar

VIDA_MEDIA_DIAS = 45        # una visita de hace 45 dias pesa la mitad que una de hoy
SIGMA_HORAS = 1.5           # que tan similares son los horarios
PERMANENCIA_DEFECTO = 60    # si no hay datos de permanencia supone 60 mins
PESO_NO_SHOW = 0.3          # una reserva a la que no llego cuenta menos

PESOS_HISTORIAL = {
    "afinidad": 0.35, "horario": 0.20, "dia": 0.05,
    "disponibilidad": 0.15, "cercania": 0.15, "costo": 0.10, #importancia de las caracteristicas en %
}
PESOS_NUEVO = {"popularidad": 0.35, "disponibilidad": 0.25, "cercania": 0.30, "costo": 0.10} #pesos por defecto

#Convertir horas a minutos, para las matematicas
def _minutos(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])

#convertir minutos a hora legible
def _hhmm(minutos):
    minutos = int(round(minutos)) % (24 * 60)
    return f"{minutos // 60:02d}:{minutos % 60:02d}"

#Diferencia entre dos horas para escoger la menor para que no se pase el dia
def _diferencia_horas(a_min, b_min):
    d = abs(a_min - b_min) % (24 * 60)
    return min(d, 24 * 60 - d) / 60

#determinar que tan parecido es un horario del horario abitual del conductor
def _kernel(horas):
    return math.exp(-(horas ** 2) / (2 * SIGMA_HORAS ** 2))

#Calcular la distancia geigrafica entre dos ubicaciones
def distancia_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

#Convertir a COP
def _cop(valor):
    return "$" + f"{int(valor):,}".replace(",", ".")

#Comprobar parqueaderos abiertos
def _abierto(p, hora_min):
    try:
        cierre = _minutos(p["cierre"])
        if cierre >= 23 * 60 + 59:   # "23:59" = abierto hasta medianoche
            cierre = 24 * 60
        return _minutos(p["apertura"]) <= hora_min < cierre
    except (KeyError, TypeError, ValueError):
        return True

#Hora habitualque suele llegar el conductor, una visita actual tiene mas importancia
def _hora_media(horas_min, pesos):
    if not horas_min:
        return None
    #Convertir horas en coordenadas circulares
    x = sum(w * math.cos(2 * math.pi * h / 1440) for h, w in zip(horas_min, pesos))
    y = sum(w * math.sin(2 * math.pi * h / 1440) for h, w in zip(horas_min, pesos))
    if abs(x) < 1e-9 and abs(y) < 1e-9:
        return horas_min[0]
    return (math.atan2(y, x) / (2 * math.pi) * 1440) % 1440

#Crear perfil del conductor
def construir_perfil(historial, ahora):
    visitas = defaultdict(list)      
    horas, pesos, estadias = [], [], []
    tipos = Counter()

    #Analizar cada reserva del usuario
    for h in historial:
        #Antiguedad de cada visita
        dias = max(0.0, (ahora - h["llegada"]).total_seconds() / 86400)
        #Visitas recientes tienen mayor influencia que las antiguas
        peso = 0.5 ** (dias / VIDA_MEDIA_DIAS)
        #Si nunca llego esa reserva no tiene peso
        if h.get("estado") == "no_llego":
            peso *= PESO_NO_SHOW
        hora_min = h["llegada"].hour * 60 + h["llegada"].minute
        #Agrupar las visitas
        visitas[h["id_parqueadero"]].append((hora_min, peso, h["llegada"].weekday() >= 5))
        #Almacena las horas y sus pesos para calcular la hora habitual
        horas.append(hora_min)
        pesos.append(peso)
        #Tiempo estadia
        if h.get("minutos_estadia"):
            estadias.append(h["minutos_estadia"])

            #Vehiculos utilizados
        if h.get("tipo_vehiculo"):
            tipos[h["tipo_vehiculo"]] += 1
    #Suma los pesos de cada visita
    frecuencia = {p: sum(v[1] for v in lista) for p, lista in visitas.items()}
    favorito = max(frecuencia, key=frecuencia.get) if frecuencia else None
    hora_habitual = _hora_media(horas, pesos)
    return {
        "visitas": visitas,
        "frecuencia": frecuencia,
        "favorito": favorito,
        "hora_habitual": hora_habitual,
        "permanencia": round(sum(estadias) / len(estadias)) if estadias else None,
        "tipo_frecuente": tipos.most_common(1)[0][0] if tipos else None,
        "total_reservas": len(historial),
    }

#Recomienda en base a historial, parqueaderos, popularidad, ahora(fecha y hora actual), hora de recomendacioness, si es fin de semana, tipo de vehiculo, ubicacion y cantidad de recomendaciones
def recomendar(historial, parqueaderos, popularidad, ahora, hora_min=None, es_finde=None,
            tipo_vehiculo=None, lat=None, lng=None, limite=3):
    perfil = construir_perfil(historial, ahora) #historial del conductor
    tipo = tipo_vehiculo or perfil["tipo_frecuente"] or "carro" #Vehiculo mas usado
    #Usar la hora actual
    if hora_min is None:
        hora_min = ahora.hour * 60 + ahora.minute
    #Determinar si es fin de semana
    if es_finde is None:
        es_finde = ahora.weekday() >= 5
    #Permanencia del conductor
    permanencia = perfil["permanencia"] or PERMANENCIA_DEFECTO
    #Identificar si hay historial y ubicacion
    con_historial = perfil["total_reservas"] > 0
    con_ubicacion = lat is not None and lng is not None

    #Los parquaderos candidatos
    candidatos = []
    #Comprobar cupos disponibles
    for p in parqueaderos:
        cupos = (p.get("cupos") or {}).get(tipo) or {"total": 0, "disponibles": 0}
        #Si no hay cupos dispoibles lo pasa
        if not cupos.get("total") or cupos.get("disponibles", 0) <= 0:
            continue
        #Comprobar horario
        if not _abierto(p, hora_min):
            continue
        #Estimacion del costo
        tarifa = (p.get("tarifas") or {}).get(tipo) or {}
        costo = liquidar(permanencia, tarifa.get("minuto") or 0, tarifa.get("plena") or 0)
        #Si el usuario proporciona ubicacion y el parqueadero tiene coordenadas calcula la distancia
        distancia = None
        if con_ubicacion and p.get("lat") is not None and p.get("lng") is not None:
            distancia = distancia_km(lat, lng, p["lat"], p["lng"])
        #Se generan los candidatos
        candidatos.append({"p": p, "cupos": cupos, "costo": costo, "distancia": distancia})

    #Si no hay parqueaderos que cumplan
    if not candidatos:
        return {
            "modelo": "historial" if con_historial else "nuevo_usuario",
            "perfil": _perfil_publico(perfil, tipo, permanencia, parqueaderos),
            "recomendaciones": [],
            "mensaje": f"Ahora no hay parqueaderos abiertos con cupos de {tipo}",
        }

    # 2) Caracteristicas normalizadas 0..1
    max_frec = max(perfil["frecuencia"].values(), default=0) or 1
    max_pop = max(popularidad.values(), default=0) or 1
    costos_validos = [c["costo"]["total"] for c in candidatos if c["costo"]["total"] > 0]
    costo_min = min(costos_validos) if costos_validos else 0

    for c in candidatos:
        pid = c["p"]["id"]
        visitas = perfil["visitas"].get(pid, [])
        f = {
            "afinidad": perfil["frecuencia"].get(pid, 0) / max_frec,
            "disponibilidad": c["cupos"]["disponibles"] / c["cupos"]["total"],
            "popularidad": popularidad.get(pid, 0) / max_pop,
            "costo": (costo_min / c["costo"]["total"]) if c["costo"]["total"] > 0 and costo_min else 1.0,
            "cercania": 1 / (1 + c["distancia"] / 3) if c["distancia"] is not None else 0.0,
        }
        if visitas:
            suma = sum(v[1] for v in visitas) or 1
            f["horario"] = sum(v[1] * _kernel(_diferencia_horas(v[0], hora_min)) for v in visitas) / suma
            f["dia"] = sum(v[1] for v in visitas if v[2] == es_finde) / suma
        else:
            # No ha ido a este: se usa su hora habitual general, con la mitad del peso
            habitual = perfil["hora_habitual"]
            f["horario"] = 0.5 * _kernel(_diferencia_horas(habitual, hora_min)) if habitual is not None else 0.0
            f["dia"] = 0.0
        c["f"] = f

    # 3) Pesos segun haya historial y ubicacion
    pesos = dict(PESOS_HISTORIAL if con_historial else PESOS_NUEVO)
    if not con_ubicacion:
        pesos.pop("cercania", None)
    total_pesos = sum(pesos.values())
    pesos = {k: v / total_pesos for k, v in pesos.items()}

    for c in candidatos:
        c["puntaje"] = sum(c["f"][k] * w for k, w in pesos.items())

    candidatos.sort(key=lambda c: (-c["puntaje"], c["distancia"] if c["distancia"] is not None else 0, c["p"]["id"]))

    recomendaciones = []
    for c in candidatos[:limite]:
        p = c["p"]
        recomendaciones.append({
            "id": p["id"],
            "nombre": p["nombre"],
            "sector": p.get("sector"),
            "puntaje": round(c["puntaje"] * 100),
            "tipo_vehiculo": tipo,
            "cupos_libres": c["cupos"]["disponibles"],
            "distancia_km": round(c["distancia"], 2) if c["distancia"] is not None else None,
            "costo_estimado": {
                "minutos": permanencia,
                "subtotal": c["costo"]["subtotal"],
                "iva": c["costo"]["iva"],
                "total": c["costo"]["total"],
            },
            "motivos": _motivos(c, perfil, permanencia, tipo, con_historial),
            "factores": {k: round(v, 3) for k, v in c["f"].items()},
        })

    return {
        "modelo": "historial" if con_historial else "nuevo_usuario",
        "perfil": _perfil_publico(perfil, tipo, permanencia, parqueaderos),
        "hora_consultada": _hhmm(hora_min),
        "pesos": {k: round(v, 3) for k, v in pesos.items()},
        "recomendaciones": recomendaciones,
    }


def _motivos(c, perfil, permanencia, tipo, con_historial):
    f, p = c["f"], c["p"]
    motivos = []
    veces = len(perfil["visitas"].get(p["id"], []))
    if veces:
        motivos.append(f"Lo has usado {veces} {'vez' if veces == 1 else 'veces'}")
    if f.get("horario", 0) >= 0.6 and perfil["hora_habitual"] is not None:
        motivos.append(f"Sueles llegar cerca de las {_hhmm(perfil['hora_habitual'])}")
    if not con_historial and f.get("popularidad", 0) >= 0.5:
        motivos.append("Popular entre los conductores de TRIA")
    if c["distancia"] is not None:
        motivos.append(f"A {c['distancia']:.1f} km de ti")
    motivos.append(f"{c['cupos']['disponibles']} cupos libres de {tipo}")
    motivos.append(
        f"Aprox. {_cop(c['costo']['total'])} con IVA por {permanencia} min"
        + (" (tu permanencia habitual)" if perfil["permanencia"] else "")
    )
    return motivos


def _perfil_publico(perfil, tipo, permanencia, parqueaderos):
    nombres = {p["id"]: p["nombre"] for p in parqueaderos}
    return {
        "reservas_analizadas": perfil["total_reservas"],
        "parqueadero_favorito": nombres.get(perfil["favorito"]) if perfil["favorito"] else None,
        "hora_habitual": _hhmm(perfil["hora_habitual"]) if perfil["hora_habitual"] is not None else None,
        "permanencia_promedio_min": perfil["permanencia"],
        "permanencia_usada_min": permanencia,
        "tipo_vehiculo": tipo,
    }