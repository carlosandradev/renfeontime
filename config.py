from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")

# Horario laboral y ventana de monitoreo (Lunes a Viernes)
WORK_START_HOUR = 9
WORK_START_MIN = 0

# Objetivo de llegada al edificio (Majorel / Teleperformance Las Ventas)
# Calibrado con tu viaje real: el tren C-4b de las 07:54/07:55 en Tres Cantos te deja a las 08:50 exactas.
TARGET_ARRIVAL_HOUR = 8
TARGET_ARRIVAL_MIN = 50

# Ventana activa de monitoreo minuto a minuto
MONITOR_START_HOUR = 6
MONITOR_START_MIN = 0
MONITOR_END_HOUR = 9
MONITOR_END_MIN = 0

# Intervalo entre chequeos (segundos)
POLL_INTERVAL_SECONDS = 60

# Checkpoints diarios fijos (hora, minuto):
# - 06:00: Buenos días + estado inicial
# - 07:20: Ventana clave de decisión (por si hay retrasos y conviene salir al bus 712/713/M-607 sin bajar a Renfe)
# - 07:40: Confirmación final antes de salir hacia la Renfe para coger el tren de las 07:54/07:55
CHECKPOINT_TIMES = [
    (6, 0),
    (7, 20),
    (7, 40),
]

# Tiempos reales calibrados con tu trayecto (en minutos)
# Tren 07:54 -> llegada 08:50 = 55 min desde andén + 4 min caminando + 3 min margen andén = 62 min totales
PLAN_A_TIMINGS = {
    "walk_to_renfe": 4,           # Casa -> andén Tres Cantos
    "platform_margin": 3,         # Llegar al andén 3 min antes del tren de las 07:54/07:55
    "renfe_c4b": 24,              # Tres Cantos -> Nuevos Ministerios
    "metro_l6_and_transfer": 11,  # Transbordo + L6 Nuevos Ministerios -> Diego de León
    "metro_l5_and_transfer": 11,  # Transbordo + L5 Diego de León -> El Carmen
    "walk_to_office": 9,          # Metro El Carmen -> Majorel/Teleperformance Las Ventas
}
# Total Plan A normal = 62 min -> para llegar 08:50, salida óptima = 07:48 (coge el tren 07:54/07:55)

PLAN_B_TIMINGS = {
    "bus_m607_to_pza_castilla": 32,      # Hora punta mañana en M-607
    "metro_pza_castilla_to_carmen": 22,  # L9 (Núñez de Balboa) + L5 (El Carmen) o L10/L1 + L5
    "walk_to_office": 9,
    "bus_wait_buffer": 5,
}
# Total Plan B (con 10 min caminando al Ayuntamiento 712) = 78 min -> salida óptima = 07:32 para llegar 08:50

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
