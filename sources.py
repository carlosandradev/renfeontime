from __future__ import annotations

import datetime as dt
import re
from typing import Any

import certifi
import requests
from bs4 import BeautifulSoup

import config

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9",
}

TIMEOUT = 15


def _get(url: str, extra_headers: dict[str, str] | None = None, **kwargs: Any) -> requests.Response:
    hdrs = {**HEADERS, **(extra_headers or {})}
    return requests.get(
        url,
        headers=hdrs,
        timeout=TIMEOUT,
        verify=certifi.where(),
        **kwargs,
    )


def fetch_renfe_status() -> dict[str, Any]:
    """Consulta Renfe GTFS-RT (alerts, trip_updates, vehicle_positions) para C-4b Madrid."""
    result: dict[str, Any] = {
        "ok": True,
        "alerts": [],
        "max_delay_min": 0,
        "delayed_trains": [],
        "active_c4_trains": 0,
        "error": None,
    }

    # 1. Alertas oficiales de servicio
    try:
        resp = _get(config.RENFE_ALERTS_URL)
        resp.raise_for_status()
        data = resp.json()
        seen_texts: set[str] = set()
        for entity in data.get("entity", []):
            alert = entity.get("alert", {})
            informed = alert.get("informedEntity", [])
            translations = alert.get("descriptionText", {}).get("translation", [])
            text = translations[0].get("text", "").strip() if translations else ""
            if not text:
                continue

            route_ids = [str(ie.get("routeId", "")) for ie in informed]
            stop_ids = [str(ie.get("stopId", "")) for ie in informed]
            is_madrid_c4 = any(
                r.startswith("10T") and ("C4" in r.upper()) for r in route_ids
            )
            is_our_stop = any(
                s in {config.RENFE_STOP_TRES_CANTOS, config.RENFE_STOP_NUEVOS_MINISTERIOS}
                for s in stop_ids
            )
            low = text.lower()
            is_madrid_route = any(r.startswith("10T") for r in route_ids) or "#mad" in low
            matches_kw = is_madrid_route and any(kw in low for kw in config.RENFE_KEYWORDS)

            # Ignorar avisos menores de ascensores/aseos/escaleras si no afectan trenes
            is_minor_facility = any(
                w in low for w in ("ascensor", "escalera mecánica", "aseos", "taquilla")
            ) and not any(
                w in low for w in ("retraso", "demora", "interrump", "suspend", "incidencia", "detenid")
            )

            # Ignorar cierres de la estación de Sol por aglomeraciones (tú bajas antes, en Nuevos Ministerios)
            is_sol_only_closure = (
                "no efectuarán parada en la estación de sol" in low
                or ("aglomeraciones" in low and "sol" in low and "nuevos ministerios" not in low)
            )

            if (is_madrid_c4 or is_our_stop or matches_kw) and not is_minor_facility and not is_sol_only_closure:
                clean_text = re.sub(r"\s+", " ", text).strip()
                if clean_text not in seen_texts:
                    seen_texts.add(clean_text)
                    result["alerts"].append(clean_text)
    except Exception as exc:
        result["error"] = f"Renfe alerts error: {exc}"

    # 2. Retrasos en tiempo real (trip_updates)
    try:
        resp = _get(config.RENFE_TRIP_UPDATES_URL)
        resp.raise_for_status()
        data = resp.json()
        for entity in data.get("entity", []):
            tu = entity.get("tripUpdate", {})
            trip_id = str(tu.get("trip", {}).get("tripId", ""))
            # Madrid = prefijo 10, línea C4 / C4a / C4b
            if not (trip_id.startswith("10") and "C4" in trip_id.upper()):
                continue
            for stu in tu.get("stopTimeUpdate", []):
                delay_sec = None
                for key in ("arrival", "departure"):
                    if key in stu and "delay" in stu[key]:
                        delay_sec = stu[key]["delay"]
                        break
                if delay_sec is None:
                    continue
                # Filtrar bugs conocidos de Renfe cerca de medianoche (-86400s) o valores absurdos
                if delay_sec < -600 or delay_sec > 10800:
                    continue
                delay_min = round(delay_sec / 60)
                if delay_min >= config.DELAY_WARNING_MIN:
                    result["delayed_trains"].append(
                        {
                            "trip_id": trip_id,
                            "stop_id": str(stu.get("stopId", "")),
                            "delay_min": delay_min,
                        }
                    )
                    if delay_min > result["max_delay_min"]:
                        result["max_delay_min"] = delay_min
    except Exception as exc:
        prev = result["error"]
        result["error"] = f"{prev}; trip_updates error: {exc}" if prev else f"trip_updates error: {exc}"

    # 3. Trenes activos en C-4 / C-4b (vehicle_positions)
    try:
        resp = _get(config.RENFE_VEHICLES_URL)
        resp.raise_for_status()
        data = resp.json()
        active = 0
        for entity in data.get("entity", []):
            veh = entity.get("vehicle", {})
            trip_id = str(veh.get("trip", {}).get("tripId", ""))
            label = str(veh.get("vehicle", {}).get("label", ""))
            if trip_id.startswith("10") and ("C4" in trip_id.upper() or "C4" in label.upper()):
                active += 1
        result["active_c4_trains"] = active
    except Exception:
        pass

    if result["alerts"] or result["max_delay_min"] >= config.DELAY_WARNING_MIN:
        result["ok"] = False

    return result


def fetch_metro_status() -> dict[str, Any]:
    """Consulta el estado oficial en tiempo real de Metro de Madrid (L6, L5 y alternativas L9, L10, L1)."""
    result: dict[str, Any] = {
        "ok_primary": True,
        "incidents": {},  # {"linea-6": {"severity": "rojo", "text": "..."}, ...}
        "error": None,
    }
    try:
        resp = _get(config.METRO_URL)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        ul = soup.find("ul", class_="list__incidencias-linea")
        if ul:
            for li in ul.find_all("li", class_="element__incidencias-linea"):
                img = li.find("img")
                line_key = None
                if img:
                    classes = img.get("class", [])
                    src = img.get("src", "")
                    for c in classes:
                        m = re.search(r"linea-(\d+)", c)
                        if m:
                            line_key = f"linea-{m.group(1)}"
                            break
                    if not line_key:
                        m = re.search(r"linea-(\d+)", src)
                        if m:
                            line_key = f"linea-{m.group(1)}"

                span = li.find("span")
                severity = "aviso"
                if span:
                    span_cls = " ".join(span.get("class", []))
                    if "rojo" in span_cls:
                        severity = "rojo"
                    elif "amarillo" in span_cls or "naranja" in span_cls:
                        severity = "amarillo"

                p = li.find("p", class_="text__inc-alert")
                text = p.get_text(" ", strip=True) if p else "Incidencia activa"

                if line_key:
                    result["incidents"][line_key] = {
                        "severity": severity,
                        "text": text,
                    }
                    if line_key in config.METRO_PRIMARY_LINES:
                        result["ok_primary"] = False
    except Exception as exc:
        result["error"] = f"Metro error: {exc}"

    return result


def fetch_bus_arrivals() -> dict[str, Any]:
    """Consulta tiempos reales de paso en CRTM para las 3 paradas Plan B en Tres Cantos."""
    now = dt.datetime.now(config.TZ)
    stops_data: dict[str, Any] = {}

    for key, cfg in config.BUS_STOPS.items():
        cod_stop = cfg["cod_stop"]
        arrivals: list[dict[str, Any]] = []
        error = None
        try:
            url = (
                f"https://www.crtm.es/widgets/api/GetStopsTimes.php"
                f"?codStop={cod_stop}&type=1&orderBy=2&stopTimesByIti=3"
            )
            resp = _get(
                url,
                extra_headers={
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            times = payload.get("stopTimes", {}).get("times", {}).get("Time", [])
            if isinstance(times, dict):
                times = [times]

            for item in times:
                line_num = str(item.get("line", {}).get("shortDescription", "")).strip()
                dest = str(item.get("destination", "")).upper()
                if line_num not in cfg["lines"]:
                    continue
                if cfg["dest_filter"] and cfg["dest_filter"] not in dest:
                    continue
                # Asegurar que NO sea sentido salida desde Madrid (ej. MADRID - COLMENAR)
                if dest.startswith("MADRID"):
                    continue

                raw_time = item.get("time")
                if not raw_time:
                    continue
                try:
                    eta_dt = dt.datetime.fromisoformat(raw_time)
                    if eta_dt.tzinfo is None:
                        eta_dt = eta_dt.replace(tzinfo=config.TZ)
                    wait_min = max(0, round((eta_dt - now).total_seconds() / 60))
                    arrivals.append(
                        {
                            "line": line_num,
                            "eta_str": eta_dt.strftime("%H:%M"),
                            "wait_min": wait_min,
                        }
                    )
                except ValueError:
                    continue

            arrivals.sort(key=lambda x: x["wait_min"])
        except Exception as exc:
            error = str(exc)

        stops_data[key] = {
            "label": cfg["label"],
            "cod_stop": cod_stop,
            "walk_min": cfg["walk_min"],
            "arrivals": arrivals[:6],
            "error": error,
        }

    return stops_data
