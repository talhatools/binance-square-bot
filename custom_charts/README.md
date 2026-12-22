# Custom Chart Images (`custom_charts/`)

Agar aap chahte hain ke bot auto chart generate karne ke bajaye **seedha aapki apni image** Binance Square par post kare:

1. Apni `.png`, `.jpg`, `.jpeg`, ya `.webp` image is folder (`custom_charts/`) me daal dein.
   - Coin-specific image: e.g. `BTCUSDT.png`, `ETHUSDT.jpg` (sab se pehle match hoti hai).
   - Default image for all coins: `default.png` / `default.jpg`.
   - Agar multiple images rakhi hon to bot automatically rotate karega.
2. `.env` ya GitHub Actions Variables me set karein:
   ```env
   CHART_STYLE=custom_image
   ```
   *(Ya kisi ek specific file/URL ke liye `CUSTOM_CHART_IMAGE=custom_charts/my_chart.png` ya `https://.../chart.png` set kar sakte hain.)*
