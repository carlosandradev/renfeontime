from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any

import config


def _minutes_to_hhmm(base_date: dt.date, total_minutes: int) -> str:
    h, m = divmod(max(0, total_minutes), 60)
    return f"{h % 24:02d}:{m:02d}"


def _best_metro_from_plaza_castilla(metro: dict[str, Any]) -> str:
    inc = metro.get("incidents", {})
    if "linea-9" not in inc and "linea-5" not in inc:
        return "Metro L9 (→ Núñez de Balboa) + L5 (→ El Carmen)"
    if "linea-10" not in inc and "linea-5" not in inc:
        return "Metro L10 (→ Alonso Martínez) + L5 (→ El Carmen)"
    if "linea-1" not in inc and "linea-6" not in inc and "linea-5" not in inc:
        return "Metro L1 (→ Cuatro Caminos) + L6 (→ Diego de León) + L5 (→ El Carmen)"
    return "Metro L9 o bus EMT desde Plaza de Castilla hacia Ventas/El Carmen"


def evaluate_commute(
    renfe: dict[str, Any],
    metro: dict[str, Any],
    buses: dict[str, Any],
    now: dt.datetime | None = None,
) -> dict[str, Any]:
    """
    Plan A (normal): C-4b Tres Cantos -> Nuevos Ministerios a las 08:00 máx + 45 min caminando (llegada ~08:45).
    Plan B (solo si el tren falla o se retrasa >= 12 min): Bus 827 (Canillejas + L5) o 712 (Pza. Castilla + L9/L5).
    """
    now = now or dt.datetime.now(config.TZ)
    target_nm_min = config.TARGET_NM_HOUR * 60 + config.TARGET_NM_MIN          # 08:00 = 480
    target_work_min = config.TARGET_ARRIVAL_HOUR * 60 + config.TARGET_ARRIVAL_MIN  # 08:45 = 525

    renfe_delay = renfe.get("max_delay_min", 0)
    renfe_alerts = renfe.get("alerts", [])

    # Plan A solo depende de Renfe C-4b (caminas desde Nuevos Ministerios, no usas Metro)
    reasons: list[str] = []
    severity = "normal"

    if renfe_alerts:
        severity = "plan_b"
        reasons.append(renfe_alerts[0])

    if renfe_delay >= config.DELAY_PLAN_B_MIN:
        severity = "plan_b"
        reasons.append(f"Retraso de +{renfe_delay} min en C-4b")
    elif renfe_delay >= config.DELAY_WARNING_MIN:
        if severity == "normal":
            severity = "warning"
        reasons.append(f"Retraso leve de +{renfe_delay} min en C-4b")

    if (
        now.weekday() < 5
        and (6, 30) <= (now.hour, now.minute) <= (8, 30)
        and renfe.get("active_c4_trains", 1) == 0
        and not renfe.get("error")
    ):
        severity = "plan_b"
        reasons.append("Sin trenes C-4 circulando en el radar de Renfe")

    # Cuenta atrás para bajarse en Nuevos Ministerios a las 08:00
    to_nm_min = sum(config.PLAN_A_TO_NM_TIMINGS.values()) + renfe_delay
    plan_a_leave_min = target_nm_min - to_nm_min
    plan_a_board_min = target_nm_min - (config.PLAN_A_TO_NM_TIMINGS["renfe_c4b"] + renfe_delay)

    plan_a_leave_str = _minutes_to_hhmm(now.date(), plan_a_leave_min)
    plan_a_board_str = _minutes_to_hhmm(now.date(), plan_a_board_min)

    # Cuenta atrás para Plan B (bus 827 / 712 Ayuntamiento -> llegar 08:45)
    plan_b_total = sum(config.PLAN_B_TIMINGS.values())
    plan_b_leave_min = target_work_min - plan_b_total
    plan_b_leave_str = _minutes_to_hhmm(now.date(), plan_b_leave_min)

    # Elegir mejor bus priorizando 827 y 712 (Ayuntamiento), luego 713 y Puente Rojo
    best_bus_hint = None
    priority_candidates = []
    other_candidates = []
    for key, stop in buses.items():
        walk = stop["walk_min"]
        for arr in stop.get("arrivals", []):
            if arr["wait_min"] >= walk:
                item = {
                    "stop_label": stop["label"],
                    "line": arr["line"],
                    "eta_str": arr["eta_str"],
                    "wait_min": arr["wait_min"],
                    "walk_min": walk,
                    "leave_in_min": arr["wait_min"] - walk,
                }
                if arr["line"] in {"827", "712"}:
                    priority_candidates.append(item)
                else:
                    other_candidates.append(item)

    if priority_candidates:
        priority_candidates.sort(key=lambda x: x["wait_min"])
        best_bus_hint = priority_candidates[0]
    elif other_candidates:
        other_candidates.sort(key=lambda x: x["wait_min"])
        best_bus_hint = other_candidates[0]

    # Fingerprint de estado para alertar minuto a minuto solo cuando cambia algo real
    state_obj = {
        "severity": severity,
        "renfe_alerts": renfe_alerts,
        "renfe_delay_bucket": (renfe_delay // 5) * 5,
    }
    fingerprint = hashlib.sha256(
        json.dumps(state_obj, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:12]

    return {
        "severity": severity,
        "reasons": reasons,
        "plan_a_leave_str": plan_a_leave_str,
        "plan_a_board_str": plan_a_board_str,
        "plan_b_leave_str": plan_b_leave_str,
        "plan_b_total_min": plan_b_total,
        "best_bus_hint": best_bus_hint,
        "metro_from_pza_castilla": _best_metro_from_plaza_castilla(metro),
        "fingerprint": fingerprint,
    }


def _format_bus_section(buses: dict[str, Any]) -> str:
    lines = ["🚌 <b>Buses disponibles ahora (CRTM en vivo):</b>"]
    for stop in buses.values():
        arrivals = stop.get("arrivals", [])
        if arrivals:
            parts = [f"<b>{a['line']}</b> ({a['eta_str']}, en {a['wait_min']}m)" for a in arrivals[:3]]
            lines.append(f"• {stop['label']}: " + " · ".join(parts))
    return "\n".join(lines)


def format_telegram_message(
    renfe: dict[str, Any],
    metro: dict[str, Any],
    buses: dict[str, Any],
    eval_res: dict[str, Any],
    header: str | None = None,
    force_buses: bool = False,
    now: dt.datetime | None = None,
) -> str:
    now = now or dt.datetime.now(config.TZ)
    sev = eval_res["severity"]
    hora = now.strftime("%H:%M")

    # 1. TODO NORMAL -> Mensaje limpio, corto y sin ruido de buses ni metro
    if sev == "normal" and not force_buses:
        title = header or f"🟢 <b>Renfe C-4b normal ({hora})</b>"
        return (
            f"{title}\n\n"
            f"✅ <b>C-4b Tres Cantos → Nuevos Ministerios</b> sin retrasos.\n"
            f"⏰ Sal de casa a las <b>{eval_res['plan_a_leave_str']}</b> "
            f"(coger tren ~<b>{eval_res['plan_a_board_str']}</b> → bajas en Nuevos Ministerios a las <b>08:00</b> "
            f"y con tus 45 min caminando llegas a las <b>08:45</b>).\n"
            f"<i>Responde \"ya\" o \"subí\" cuando tomes el transporte para no avisarte más hoy.</i>"
        )

    # 2. RETRASO LEVE (5-11 min) -> Todavía sirve el tren saliendo un poco antes
    if sev == "warning" and not force_buses:
        delay = renfe.get("max_delay_min", 0)
        title = header or f"🟡 <b>Aviso C-4b: retraso +{delay} min ({hora})</b>"
        return (
            f"{title}\n\n"
            f"⚠️ El C-4b lleva <b>+{delay} min</b> de retraso. Aún te sirve si adelantas la salida:\n"
            f"⏰ Sal de casa a las <b>{eval_res['plan_a_leave_str']}</b> para bajarte en Nuevos Ministerios a las 08:00.\n"
            f"<i>Si empeora, te aviso al instante con los horarios del 827 y 712.</i>"
        )

    # 3. PLAN B (el tren NO es opción o el usuario pidió /bus) -> Mostrar buses claros (827 y 712 primero)
    title = header or f"🔴 <b>NO USES RENFE — Activa Plan B ({hora})</b>"
    parts = [title]

    if renfe.get("alerts"):
        parts.append(f"🚨 <b>Motivo C-4b:</b> {renfe['alerts'][0][:200]}")
    elif renfe.get("max_delay_min", 0) >= config.DELAY_PLAN_B_MIN:
        parts.append(f"🚨 <b>Motivo C-4b:</b> Retraso de <b>+{renfe['max_delay_min']} min</b> (no compensa esperar el tren).")

    best = eval_res.get("best_bus_hint")
    if best:
        if best["line"] == "827":
            metro_leg = "En Canillejas toma <b>Metro L5 directa → El Carmen</b>."
        else:
            metro_leg = f"En Plaza de Castilla toma <b>{eval_res['metro_from_pza_castilla']}</b>."
        parts.append(
            f"\n👉 <b>Mejor ruta ahora:</b> sal en <b>{best['leave_in_min']} min</b> para coger el "
            f"<b>{best['line']}</b> de las <b>{best['eta_str']}</b> ({best['stop_label']}).\n"
            f"🚇 {metro_leg}"
        )
    else:
        parts.append(
            f"\n👉 <b>Plan B (salir ~{eval_res['plan_b_leave_str']}):</b>\n"
            f"• <b>827</b> (Ayuntamiento) → Canillejas + <b>Metro L5 directa → El Carmen</b>\n"
            f"• <b>712</b> (Ayuntamiento) → Plaza de Castilla + <b>{eval_res['metro_from_pza_castilla']}</b>"
        )

    parts.append("\n" + _format_bus_section(buses))

    # Solo avisar de Metro L5 si tiene incidencia (afecta a la llegada a El Carmen en Plan B)
    l5 = metro.get("incidents", {}).get("linea-5")
    if l5:
        parts.append(f"\n⚠️ <b>Ojo Metro L5:</b> {l5['text']}")

    return "\n".join(parts)
