# Monitor de Transporte: Tres Cantos → Majorel / Teleperformance (Las Ventas)

Automatización gratuita en la nube que revisa **minuto a minuto de lunes a viernes (06:00 – 09:00 hora Madrid)** el estado real de tu trayecto y te avisa por **Telegram**.

## Qué monitoriza en tiempo real
- **Renfe Cercanías C-4b** (`gtfsrt.renfe.com`): incidencias oficiales, retrasos en tiempo real y trenes activos en el corredor Tres Cantos → Nuevos Ministerios.
- **Metro de Madrid** (`metromadrid.es`): incidencias en vivo en **Línea 6** y **Línea 5**, además de **L9, L10 y L1** para elegir la mejor combinación si activas Plan B.
- **Autobuses Interurbanos CRTM** (`crtm.es` en tiempo real):
  - `8_12508` — **712** en Av. Encuartes - Ayuntamiento (sentido Madrid Plaza de Castilla)
  - `8_09096` — **713 / 712 / 716** en Pza. Puerta Madrid / detrás del C.C. (sentido Madrid)
  - `8_06633` — **721, 722, 724, 725, 726** en Ctra. M-607 - Puente Rojo / Hotel Eurostars (sentido Madrid)

## Cómo activarlo en la nube gratis (GitHub Actions)
1. Crea un repositorio en GitHub (recomendado **público** para tener minutos ilimitados gratis; tus credenciales nunca se suben al código, `.env` está en `.gitignore`).
2. Sube esta carpeta a GitHub:
   ```bash
   git init
   git add .
   git commit -m "Monitor transporte Tres Cantos -> Las Ventas"
   git branch -M main
   git remote add origin https://github.com/TU_USUARIO/transportapp.git
   git push -u origin main
   ```
3. En GitHub, ve a **Settings → Secrets and variables → Actions → New repository secret** y añade:
   - `TELEGRAM_BOT_TOKEN`: el token de tu bot
   - `TELEGRAM_CHAT_ID`: tu chat ID
4. Ve a la pestaña **Actions** y pulsa **Run workflow** (`once`) para probar que te llega el mensaje a Telegram. A partir de ahí, se ejecutará solo cada día laborable de **06:00 a 09:00**.

## Comandos en Telegram (durante 06:00 – 09:00)
Puedes escribirle en cualquier momento al bot:
- `/estado` o `/bus` → te responde al instante con el estado actual y los próximos buses en vivo.
