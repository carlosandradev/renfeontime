from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")

# Horario laboral y ventana de monitoreo (Lunes a Viernes)
WORK_START_HOUR = 9
WORK_START_MIN = 0

# Objetivo de llegada al edificio (Majorel / Teleperformance Las Ventas)
# 15 min de margen antes de las 09:00 para fichar, encender PC y adherence sin estrés
TARGET_ARRIVAL_HOUR = 8
TARGET_ARRIVAL_MIN = 45

# Ventana activa de monitoreo minuto a minuto
MONITOR_START_HOUR = 6
MONITOR_START_MIN = 0
MONITOR_END_HOUR = 9
MONITOR_END_MIN = 0

# Intervalo entre chequeos (segundos)
POLL_INTERVAL_SECONDS = 60

# Checkpoints diarios fijos (hora, minuto) en los que siempre se envía resumen de estado
CHECKPOINT_TIMES = [
    (6, 0),   # Buenos días + estado inicial
    (6, 45),  # Aviso previo por si hay que activar Plan B temprano
    (7, 15),  # Confirmación final antes de salir a la Renfe (~07:30)
]

# Tiempos estimados (en minutos)
PLAN_A_TIMINGS = {
    "walk_to_renfe": 4,
    "renfe_c4b": 24,            # Tres Cantos -> Nuevos Ministerios
    "metro_l6_and_transfer": 11,  # Nuevos Ministerios -> Diego de León
    "metro_l5_and_transfer": 11,  # Diego de León -> El Carmen
    "walk_to_office": 9,        # El Carmen -> Majorel/Teleperformance Las Ventas
    "safety_buffer": 10,        # Espera andén + margen extra primera semana
}
# Total Plan A normal = 69 min -> para llegar 08:45, límite ~07:36 (recomendado 07:30)

PLAN_B_TIMINGS = {
    "bus_m607_to_pza_castilla": 32,  # Hora punta mañana en M-607
    "metro_pza_castilla_to_carmen": 22,  # L9 (Núñez de Balboa) + L5 (El Carmen) o L10/L1 + L5
    "walk_to_office": 9,
    "safety_buffer": 10,
}

# Paradas oficiales CRTM (todas verificadas sentido Madrid - Plaza de Castilla)
BUS_STOPS = {
    "ayuntamiento_712": {
        "cod_stop": "8_12508",
        "label": "Ayuntamiento (712)",
        "walk_min": 10,
        "lines": {"712"},
        "dest_filter": "MADRID",
    },
    "cc_713": {
        "cod_stop": "8_09096",
        "label": "Detrás C.C. / Puerta Madrid (713, 712, 716)",
        "walk_min": 10,
        "lines": {"713", "712", "716"},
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
