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
        return "Metro L9 (Plaza de Castilla → Núñez de Balboa) + L5 (→ El Carmen)"
    if "linea-10" not in inc and "linea-5" not in inc:
        return "Metro L10 (Plaza de Castilla → Alonso Martínez) + L5 (→ El Carmen)"
    if "linea-1" not in inc and "linea-6" not in inc and "linea-5" not in inc:
        return "Metro L1 (→ Cuatro Caminos) + L6 (→ Diego de León) + L5 (→ El Carmen)"
    if "linea-9" not in inc:
        return "Metro L9 (→ Núñez de Balboa / Príncipe de Vergara) y caminar/bus a Ventas"
    return "Bus EMT desde Plaza de Castilla / Taxi o VTC si hay cortes múltiples en Metro"


def evaluate_commute(
    renfe: dict[str, Any],
    metro: dict[str, Any],
    buses: dict[str, Any],
    now: dt.datetime | None = None,
) -> dict[str, Any]:
    """Evalúa el estado del trayecto y calcula la hora exacta de salida recomendada."""
    now = now or dt.datetime.now(config.TZ)
    target_min = config.TARGET_ARRIVAL_HOUR * 60 + config.TARGET_ARRIVAL_MIN  # 08:45 = 525

    renfe_delay = renfe.get("max_delay_min", 0)
    renfe_alerts = renfe.get("alerts", [])
    metro_inc = metro.get("incidents", {})

    l6_inc = metro_inc.get("linea-6")
    l5_inc = metro_inc.get("linea-5")

    # Determinar severidad: "normal", "warning", "plan_b"
    reasons: list[str] = []
    severity = "normal"

    if renfe_alerts:
        severity = "plan_b"
        reasons.append(f"Incidencia oficial Renfe C-4b ({len(renfe_alerts)} aviso/s)")

    if renfe_delay >= config.DELAY_PLAN_B_MIN:
        severity = "plan_b"
        reasons.append(f"Retraso importante en C-4b: +{renfe_delay} min")
    elif renfe_delay >= config.DELAY_WARNING_MIN:
        if severity == "normal":
            severity = "warning"
        reasons.append(f"Retraso moderado en C-4b: +{renfe_delay} min")

    # Entre 06:30 y 08:45 en día laborable, si no hay ningún tren C4 activo en GPS puede haber corte
    if (
        now.weekday() < 5
        and (6, 30) <= (now.hour, now.minute) <= (8, 45)
        and renfe.get("active_c4_trains", 1) == 0
        and not renfe.get("error")
    ):
        if severity == "normal":
            severity = "warning"
        reasons.append("Sin trenes C-4 detectados en GPS de Renfe (posible parada/fallo de señal)")

    if l6_inc:
        if l6_inc.get("severity") == "rojo":
            severity = "plan_b"
        elif severity == "normal":
            severity = "warning"
        reasons.append(f"Metro L6: {l6_inc.get('text')}")

    if l5_inc:
        if l5_inc.get("severity") == "rojo":
            severity = "plan_b"
        elif severity == "normal":
            severity = "warning"
        reasons.append(f"Metro L5: {l5_inc.get('text')}")

    # Calcular dinámicamente la mejor hora exacta para salir de casa (objetivo: llegar 08:50)
    plan_a_total = sum(config.PLAN_A_TIMINGS.values()) + renfe_delay
    if l6_inc:
        plan_a_total += 12
    if l5_inc:
        plan_a_total += 12

    plan_a_leave_min = target_min - plan_a_total
    plan_a_leave_str = _minutes_to_hhmm(now.date(), plan_a_leave_min)
    plan_a_latest_str = _minutes_to_hhmm(now.date(), (9 * 60 - 5) - plan_a_total)  # Límite 08:55

    plan_b_base = sum(config.PLAN_B_TIMINGS.values()) + 10  # +10 min caminar al Ayuntamiento (712) / 713
    plan_b_leave_min = target_min - plan_b_base
    plan_b_leave_str = _minutes_to_hhmm(now.date(), plan_b_leave_min)

    # Elegir mejor bus disponible ahora mismo (que dé tiempo a llegar caminando)
    best_bus_hint = None
    best_bus_candidates = []
    for key, stop in buses.items():
        walk = stop["walk_min"]
        for arr in stop.get("arrivals", []):
            if arr["wait_min"] >= walk:
                best_bus_candidates.append(
                    {
                        "stop_label": stop["label"],
                        "line": arr["line"],
                        "eta_str": arr["eta_str"],
                        "wait_min": arr["wait_min"],
                        "walk_min": walk,
                        "leave_in_min": arr["wait_min"] - walk,
                    }
                )
    if best_bus_candidates:
        best_bus_candidates.sort(key=lambda x: x["wait_min"])
        best_bus_hint = best_bus_candidates[0]

    # Fingerprint de estado para detectar cambios minuto a minuto (sin spam)
    state_obj = {
        "severity": severity,
        "renfe_alerts": renfe_alerts,
        "renfe_delay_bucket": (renfe_delay // 5) * 5,
        "l6": l6_inc.get("text") if l6_inc else None,
        "l5": l5_inc.get("text") if l5_inc else None,
    }
    fingerprint = hashlib.sha256(
        json.dumps(state_obj, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:12]

    return {
        "severity": severity,
        "reasons": reasons,
        "plan_a_leave_str": plan_a_leave_str,
        "plan_a_latest_str": plan_a_latest_str,
        "plan_a_total_min": plan_a_total,
        "plan_b_leave_str": plan_b_leave_str,
        "plan_b_total_min": plan_b_base,
        "best_bus_hint": best_bus_hint,
        "metro_from_pza_castilla": _best_metro_from_plaza_castilla(metro),
        "fingerprint": fingerprint,
    }


def _format_bus_section(buses: dict[str, Any]) -> str:
    lines = ["🚌 <b>Próximos buses Plan B (en vivo CRTM):</b>"]
    for stop in buses.values():
        arrivals = stop.get("arrivals", [])
        if arrivals:
            parts = [f"<b>{a['line']}</b> en {a['wait_min']} min ({a['eta_str']})" for a in arrivals[:4]]
            lines.append(f"• {stop['label']} (🚶{stop['walk_min']}m): " + ", ".join(parts))
        elif stop.get("error"):
            lines.append(f"• {stop['label']}: sin datos CRTM ahora")
        else:
            lines.append(f"• {stop['label']}: sin próximos pasos aún")
    return "\n".join(lines)


def format_telegram_message(
    renfe: dict[str, Any],
    metro: dict[str, Any],
    buses: dict[str, Any],
    eval_res: dict[str, Any],
    header: str | None = None,
    include_buses: bool = False,
    now: dt.datetime | None = None,
) -> str:
    now = now or dt.datetime.now(config.TZ)
    sev = eval_res["severity"]

    if sev == "normal":
        badge = "🟢 <b>TODO NORMAL</b>"
    elif sev == "warning":
        badge = "🟡 <b>PRECAUCIÓN — RETRASO DETECTADO</b>"
    else:
        badge = "🔴 <b>ALERTA — ACTIVA PLAN B (BUS)</b>"

    title = header or f"{badge} ({now.strftime('%H:%M')})"
    parts = [title]

    if header:
        parts.append(badge)

    # Resumen por tramo
    renfe_line = "✅ <b>Renfe C-4b:</b> Servicio normal"
    if renfe.get("alerts"):
        renfe_line = f"🚨 <b>Renfe C-4b:</b> {renfe['alerts'][0][:240]}"
    elif renfe.get("max_delay_min", 0) >= config.DELAY_WARNING_MIN:
        renfe_line = f"⚠️ <b>Renfe C-4b:</b> Retraso detectado de +{renfe['max_delay_min']} min"
    elif renfe.get("error"):
        renfe_line = "⚠️ <b>Renfe C-4b:</b> Error temporal leyendo GTFS-RT"
    parts.append(renfe_line)

    metro_inc = metro.get("incidents", {})
    l6 = metro_inc.get("linea-6")
    l5 = metro_inc.get("linea-5")
    l6_str = f"🚨 L6: {l6['text']}" if l6 else "✅ L6: Normal"
    l5_str = f"🚨 L5: {l5['text']}" if l5 else "✅ L5: Normal"
    parts.append(f"🚇 <b>Metro:</b> {l6_str} | {l5_str}")

    # Recomendación clara y dinámica de salida (objetivo 08:50 en Majorel/Teleperformance)
    if sev == "normal":
        parts.append(
            f"\n⏰ <b>Hora óptima para salir de casa:</b> <b>{eval_res['plan_a_leave_str']}</b> "
            f"(para coger el C-4b de las 07:54/07:55 → llegas ~08:50 a la plataforma).\n"
            f"<i>Si prefirieras Plan B (bus 712 Ayuntamiento / 713 / M-607), saldrías a las {eval_res['plan_b_leave_str']}.</i>"
        )
    elif sev == "warning":
        parts.append(
            f"\n⚠️ <b>Retraso en C-4b — No te arriesgues a quedarte atrapado en el tren:</b>\n"
            f"• <b>Plan A adelantado:</b> sal a las <b>{eval_res['plan_a_leave_str']}</b> (trayecto est.: {eval_res['plan_a_total_min']} min)\n"
            f"• <b>O pasa directo a Plan B (bus):</b> sal a las <b>{eval_res['plan_b_leave_str']}</b> hacia el Ayuntamiento (712), Fuencaliente (713) o Puente Rojo."
        )
    else:
        best = eval_res.get("best_bus_hint")
        extra = ""
        if best:
            if best["line"] == "827":
                route_note = "🚇 Desde Canillejas: <b>Metro L5 directa → El Carmen</b> (sin transbordos)."
            else:
                route_note = f"🚇 Desde Plaza de Castilla: {eval_res['metro_from_pza_castilla']}."
            extra = (
                f"\n👉 <b>Mejor bus ahora:</b> sal en <b>{best['leave_in_min']} min</b> "
                f"para coger el <b>{best['line']}</b> de las <b>{best['eta_str']}</b> "
                f"en {best['stop_label']}."
            )
        else:
            route_note = (
                f"🚇 Desde Plaza de Castilla: {eval_res['metro_from_pza_castilla']}\n"
                f"🚇 O con el <b>827</b> (Ayuntamiento) → Canillejas + <b>Metro L5 directa → El Carmen</b>."
            )
        parts.append(
            f"\n🚨 <b>NO BAJES A LA RENFE — Activa Plan B (bus):</b> sal a las <b>{eval_res['plan_b_leave_str']}</b> "
            f"(trayecto estimado: {eval_res['plan_b_total_min']} min → llegas ~08:50).\n"
            f"{route_note}{extra}"
        )

    if include_buses or sev in ("warning", "plan_b"):
        parts.append("\n" + _format_bus_section(buses))

    # Avisar también si L10/L9/L1 tienen incidencias relevantes para Plan B
    planb_issues = [
        f"{k.replace('linea-', 'L')}: {v['text']}"
        for k, v in metro_inc.items()
        if k in config.METRO_PLANB_LINES
    ]
    if planb_issues and (include_buses or sev != "normal"):
        parts.append("ℹ️ <i>Nota Metro Plan B: " + " | ".join(planb_issues) + "</i>")

    return "\n".join(parts)
