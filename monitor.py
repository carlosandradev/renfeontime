from __future__ import annotations

import argparse
import datetime as dt
import sys
import time

from dotenv import load_dotenv

import analyzer
import config
import sources
from telegram_client import TelegramClient


def run_single_check(
    tg: TelegramClient | None,
    send: bool = True,
    header: str | None = None,
    force_buses: bool = False,
) -> tuple[dict, str]:
    now = dt.datetime.now(config.TZ)
    renfe = sources.fetch_renfe_status()
    metro = sources.fetch_metro_status()
    buses = sources.fetch_bus_arrivals()
    eval_res = analyzer.evaluate_commute(renfe, metro, buses, now=now)
    msg = analyzer.format_telegram_message(
        renfe,
        metro,
        buses,
        eval_res,
        header=header,
        force_buses=force_buses,
        now=now,
    )
    if send and tg:
        tg.send_message(msg)
    return eval_res, msg


def _in_monitor_window(now: dt.datetime) -> bool:
    cur = now.hour * 60 + now.minute
    start = config.MONITOR_START_HOUR * 60 + config.MONITOR_START_MIN
    end = config.MONITOR_END_HOUR * 60 + config.MONITOR_END_MIN
    return start <= cur <= end


PAUSE_PHRASES = {
    "/listo", "/ok", "/subi", "/subí", "/ya", "/parar", "/stop", "/pausa",
    "ya", "listo", "ok", "subi", "subí", "parar", "stop", "pausa",
    "ya subi", "ya subí", "ya lo tome", "ya lo tomé", "ya tome", "ya tomé",
    "en el tren", "en el bus", "en camino", "ya estoy", "ya sali", "ya salí",
}

RESUME_PHRASES = {
    "/reanudar", "/seguir", "/activar", "/resume",
    "reanudar", "seguir", "activar", "sigue", "vuelve",
}


def _is_pause_command(text: str) -> bool:
    low = text.strip().lower()
    if low in PAUSE_PHRASES:
        return True
    return any(
        kw in low
        for kw in ("ya sub", "ya tom", "ya lo tom", "en el tren", "en el bus", "no me digas", "para hasta")
    )


def _is_resume_command(text: str) -> bool:
    low = text.strip().lower()
    return low in RESUME_PHRASES or low.startswith("/reanudar")


def run_loop(force_window: bool = False) -> None:
    tg = TelegramClient()
    if not tg.chat_id:
        tg.discover_chat_id()

    now = dt.datetime.now(config.TZ)
    print(f"[{now.isoformat()}] Iniciando monitor Tres Cantos -> Majorel Las Ventas")

    if not force_window:
        # Si el cron de GitHub Actions (por cambio de horario verano/invierno) arranca ~1h antes, salir limpio
        cur_min = now.hour * 60 + now.minute
        start_min = config.MONITOR_START_HOUR * 60 + config.MONITOR_START_MIN
        end_min = config.MONITOR_END_HOUR * 60 + config.MONITOR_END_MIN

        if cur_min < start_min - 20 or cur_min > end_min:
            print(
                f"[{now.strftime('%H:%M')}] Fuera de la ventana 06:00-09:00 Madrid "
                f"(probable disparo DST alternativo). Saliendo sin error."
            )
            return

        # Si arrancó unos minutos antes de las 06:00 (ej. 05:55), esperar hasta las 06:00 exactas
        while True:
            now = dt.datetime.now(config.TZ)
            if (now.hour * 60 + now.minute) >= start_min:
                break
            time.sleep(10)

    # Descartar mensajes viejos pendientes antes de empezar a escuchar comandos
    tg.poll_commands()

    last_fingerprint: str | None = None
    sent_checkpoints: set[tuple[int, int]] = set()
    first_iteration = True
    paused = False

    while True:
        loop_start = time.monotonic()
        now = dt.datetime.now(config.TZ)

        if not force_window and not _in_monitor_window(now):
            print(f"[{now.strftime('%H:%M')}] Fin de ventana (09:00). Cerrando monitor.")
            break

        try:
            # Revisar primero si el usuario mandó algún mensaje (confirmación de que ya subió, pausa o consulta)
            incoming = tg.poll_commands()
            just_resumed = False
            for cid, text in incoming:
                if _is_pause_command(text):
                    paused = True
                    tg.send_message(
                        "👍 <b>¡Buen viaje!</b> Dejo de enviarte avisos por hoy.\n"
                        "<i>Si quieres que vuelva a avisarte, escribe <b>reanudar</b> (o <b>/bus</b> si necesitas buses).</i>",
                        chat_id=cid,
                    )
                    print(f"[{now.strftime('%H:%M:%S')}] Pausado por el usuario ('{text}')")
                elif _is_resume_command(text):
                    paused = False
                    just_resumed = True
                    tg.send_message("▶️ <b>Avisos reactivados.</b> Consultando estado actual...", chat_id=cid)
                    print(f"[{now.strftime('%H:%M:%S')}] Reactivado por el usuario ('{text}')")

            # Si está pausado, solo atender consultas manuales (/estado o /bus) y no enviar alertas automáticas
            if paused:
                for cid, text in incoming:
                    cmd = text.lower().split()[0]
                    if cmd in ("/estado", "/bus", "/planb", "estado", "bus"):
                        renfe = sources.fetch_renfe_status()
                        metro = sources.fetch_metro_status()
                        buses = sources.fetch_bus_arrivals()
                        eval_res = analyzer.evaluate_commute(renfe, metro, buses, now=now)
                        want_buses = cmd in ("/bus", "/planb", "bus")
                        reply = analyzer.format_telegram_message(
                            renfe,
                            metro,
                            buses,
                            eval_res,
                            header=f"📡 <b>Estado en vivo ({now.strftime('%H:%M')})</b>",
                            force_buses=want_buses,
                            now=now,
                        )
                        tg.send_message(reply, chat_id=cid)
                elapsed = time.monotonic() - loop_start
                time.sleep(max(5.0, min(15.0, config.POLL_INTERVAL_SECONDS - elapsed)))
                continue

            renfe = sources.fetch_renfe_status()
            metro = sources.fetch_metro_status()
            buses = sources.fetch_bus_arrivals()
            eval_res = analyzer.evaluate_commute(renfe, metro, buses, now=now)

            fp = eval_res["fingerprint"]

            # Comprobar si toca checkpoint fijo
            checkpoint_hit = None
            for cp in config.CHECKPOINT_TIMES:
                if cp not in sent_checkpoints and (now.hour * 60 + now.minute) >= (cp[0] * 60 + cp[1]):
                    if (now.hour * 60 + now.minute) - (cp[0] * 60 + cp[1]) <= 3:
                        checkpoint_hit = cp
                        sent_checkpoints.add(cp)
                        break

            should_send = False
            header = None

            if first_iteration:
                should_send = True
                header = f"☀️ <b>Buenos días ({now.strftime('%H:%M')})</b>"
                if (6, 0) in config.CHECKPOINT_TIMES and now.hour == 6 and now.minute <= 10:
                    sent_checkpoints.add((6, 0))
            elif just_resumed:
                should_send = True
                header = f"▶️ <b>Estado actual ({now.strftime('%H:%M')})</b>"
            elif fp != last_fingerprint:
                should_send = True
                if eval_res["severity"] == "normal":
                    header = f"✅ <b>Renfe C-4b recuperada ({now.strftime('%H:%M')})</b>"
                elif eval_res["severity"] == "warning":
                    header = f"🟡 <b>Retraso detectado en C-4b ({now.strftime('%H:%M')})</b>"
                else:
                    header = f"🔴 <b>NO USES RENFE — Activa Plan B ({now.strftime('%H:%M')})</b>"
            elif checkpoint_hit is not None:
                should_send = True
                header = f"🕒 <b>Chequeo {now.strftime('%H:%M')}</b>"

            if should_send:
                msg = analyzer.format_telegram_message(
                    renfe,
                    metro,
                    buses,
                    eval_res,
                    header=header,
                    force_buses=False,
                    now=now,
                )
                tg.send_message(msg)
                print(f"[{now.strftime('%H:%M:%S')}] Alerta enviada (sev={eval_res['severity']})")
            else:
                print(f"[{now.strftime('%H:%M:%S')}] OK sin cambios (sev={eval_res['severity']})")

            last_fingerprint = fp
            first_iteration = False

            # Responder comandos manuales (/estado, /bus, /planb) si llegaron en este ciclo
            for cid, text in incoming:
                cmd = text.lower().split()[0]
                if cmd in ("/start", "/estado", "/bus", "/planb", "estado", "bus"):
                    want_buses = cmd in ("/bus", "/planb", "bus")
                    reply = analyzer.format_telegram_message(
                        renfe,
                        metro,
                        buses,
                        eval_res,
                        header=f"📡 <b>Estado en vivo ({now.strftime('%H:%M')})</b>",
                        force_buses=want_buses,
                        now=now,
                    )
                    tg.send_message(reply, chat_id=cid)

        except Exception as exc:
            print(f"[{now.strftime('%H:%M:%S')}] Error en ciclo: {exc}", file=sys.stderr)

        elapsed = time.monotonic() - loop_start
        sleep_for = max(5.0, config.POLL_INTERVAL_SECONDS - elapsed)
        time.sleep(sleep_for)


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Monitor de transporte Tres Cantos -> Las Ventas")
    parser.add_argument("--once", action="store_true", help="Ejecuta un chequeo inmediato y sale")
    parser.add_argument("--no-send", action="store_true", help="Imprime en consola sin enviar a Telegram")
    parser.add_argument("--force-window", action="store_true", help="Ejecuta el bucle ignorando el horario 06-09")
    args = parser.parse_args()

    if args.once:
        tg = None if args.no_send else TelegramClient()
        _, msg = run_single_check(
            tg,
            send=not args.no_send,
            header=f"🧪 <b>Prueba en vivo ({dt.datetime.now(config.TZ).strftime('%H:%M')})</b>",
            force_buses=False,
        )
        print(msg)
    else:
        run_loop(force_window=args.force_window)


if __name__ == "__main__":
    main()
