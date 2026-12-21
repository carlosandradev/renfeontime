from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")

# Horario laboral y ventana de monitoreo (Lunes a Viernes)
WORK_START_HOUR = 9
WORK_START_MIN = 0

# Objetivo: bajarse en Nuevos Ministerios a las 08:00 como máximo para caminar 45 min hasta El Carmen (llegada ~08:45)
TARGET_NM_HOUR = 8
TARGET_NM_MIN = 0
WALK_NM_TO_WORK_MIN = 45

# Objetivo de llegada al trabajo para Plan B (bus + metro)
TARGET_ARRIVAL_HOUR = 8
TARGET_ARRIVAL_MIN = 45

# Ventana activa de monitoreo minuto a minuto
MONITOR_START_HOUR = 6
MONITOR_START_MIN = 0
MONITOR_END_HOUR = 9
MONITOR_END_MIN = 0

# Intervalo entre chequeos (segundos)
POLL_INTERVAL_SECONDS = 60

# Checkpoints diarios fijos (hora, minuto):
# - 06:00: Resumen corto inicial
# - 07:05: Chequeo clave antes de decidir entre Renfe o bus 827/712
# - 07:20: Confirmación final justo antes de salir a la Renfe (~07:29)
CHECKPOINT_TIMES = [
    (6, 0),
    (7, 5),
    (7, 20),
]

# Tiempos Plan A: Casa -> Renfe Tres Cantos -> Nuevos Ministerios (para bajarse a las 08:00)
PLAN_A_TO_NM_TIMINGS = {
    "walk_to_renfe": 4,    # Casa -> andén Tres Cantos
    "platform_margin": 3,  # Margen en andén antes de que salga el C-4b
    "renfe_c4b": 24,       # Tres Cantos -> Nuevos Ministerios
}
# Total hasta Nuevos Ministerios = 31 min -> para bajarse a las 08:00, salida óptima = 07:29 (+ 45 min caminando = 08:45)

# Tiempos Plan B (solo se activa si el tren no sirve por retraso/incidencia):
# 827 (Ayuntamiento -> Canillejas + L5 directa -> El Carmen) o 712 (Ayuntamiento -> Pza. Castilla + L9/L5 -> El Carmen)
PLAN_B_TIMINGS = {
    "walk_to_bus": 10,                   # Casa -> Ayuntamiento (712 / 827)
    "bus_to_interchange": 32,            # Bus hasta Canillejas (827) o Plaza de Castilla (712)
    "metro_to_carmen": 20,               # L5 directa desde Canillejas (~15m) o L9+L5 desde Pza. Castilla (~22m)
    "walk_carmen_to_office": 9,          # Metro El Carmen -> Majorel/Teleperformance
    "bus_wait_buffer": 5,
}
# Total Plan B = 76 min -> para llegar a las 08:45, salida óptima Plan B = 07:29

# Paradas oficiales CRTM (todas verificadas sentido Madrid - Plaza de Castilla / Canillejas)
BUS_STOPS = {
    "ayuntamiento_712_827": {
        "cod_stop": "8_12508",
        "label": "Ayuntamiento (712 → Pza. Castilla | 827 → Canillejas)",
        "walk_min": 10,
        "lines": {"712", "827"},
        "dest_filter": "MADRID",
    },
    "cc_713": {
        "cod_stop": "8_11106",
        "label": "Av. Parque - Pza. Fuencaliente / detrás C.C. (713)",
        "walk_min": 10,
        "lines": {"713"},
        "dest_filter": "MADRID",
    },
    "puente_rojo_m607": {
        "cod_stop": "8_06633",
        "label": "Carretera M-607 / Puente Rojo - Eurostars (721-726)",
        "walk_min": 8,
        "lines": {"721", "722", "724", "725", "726", "876"},
        "dest_filter": "MADRID",
    },
}

# Renfe Cercanías Madrid (Núcleo 10, línea C-4 / C-4b)
RENFE_ALERTS_URL = "https://gtfsrt.renfe.com/alerts.json"
RENFE_TRIP_UPDATES_URL = "https://gtfsrt.renfe.com/trip_updates.json"
RENFE_VEHICLES_URL = "https://gtfsrt.renfe.com/vehicle_positions.json"
RENFE_STOP_TRES_CANTOS = "20404"
RENFE_STOP_NUEVOS_MINISTERIOS = "18002"

# Palabras clave relevantes para alertas de Renfe en tu corredor
RENFE_KEYWORDS = [
    "c-4", "c4b", "c4 ", "#madc4",
    "tres cantos", "colmenar", "cantoblanco", "fuencarral",
    "chamartín", "chamartin", "nuevos ministerios",
    "túnel de sol", "tunel de sol", "sol",
]

# Metro de Madrid
METRO_URL = "https://www.metromadrid.es/es"
METRO_PRIMARY_LINES = {"linea-6", "linea-5"}
METRO_PLANB_LINES = {"linea-9", "linea-10", "linea-1"}

# Umbrales de retraso Renfe (en minutos)
DELAY_WARNING_MIN = 5     # Avisar si hay retraso >= 5 min
DELAY_PLAN_B_MIN = 12     # Recomendar Plan B si hay retraso >= 12 min o corte
