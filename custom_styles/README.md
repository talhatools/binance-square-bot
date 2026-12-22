# Custom Post & Chart Styles (`custom_styles/`)

Ab koi bhi user **bina Python code edit kiye** apna custom post style aur custom chart style/image add kar sakta hai. Ek baar set karne ke baad us account par **hamesha** wohi style use hoga!

## 1. Custom Post Style (`custom_styles/post_styles.json`)
- `"default"` key me apna template likhein (ya `[ ... ]` list me multiple templates likhein to har post par rotate honge).
- Use karein:
  - `.env` ya GitHub Variables me: `POST_STYLE=custom`
  - Named style ke liye: `POST_STYLE=custom:short_vip`
- Available placeholders:
  - `{cashtag}` (`$BTC`), `{coin}` (`BTCUSDT`), `{base_asset}` (`BTC`)
  - `{direction}` (`LONG`/`SHORT`), `{direction_lower}`, `{bias}` (`Bullish`/`Bearish`)
  - `{entry}`, `{entry_low}`, `{entry_high}`, `{tp1}`, `{tp2}`, `{tp3}`, `{sl}`
  - `{pct_tp1:.1f}`, `{pct_tp2:.1f}`, `{pct_tp3:.1f}`, `{pct_sl:.1f}`
  - `{risk_reward:.1f}`, `{rsi_1h:.1f}`, `{rsi_4h:.1f}`, `{ma20_1h}`, `{key_level}`, `{timeframe}`, `{timeframe_upper}`
  - `{p_entry_low}`, `{p_entry_high}`, `{p_tp1}`, `{p_tp2}`, `{p_tp3}`, `{p_sl}` (plain numbers bina `$`)

## 2. Custom Chart Theme (`custom_styles/chart_styles.json`)
- Apne chart ke colors, aspect ratio (`1:1` ya `16:9`), `bars_count`, `title_format`, `variants` (`price_range`, `impulse_bar`, `zone_arrow`, `none`), aur toggles customize karein.
- Use karein:
  - `.env` ya GitHub Variables me: `CHART_STYLE=custom`
  - Named theme ke liye: `CHART_STYLE=custom:gold_dark`

## 3. Direct Custom Chart Image (`custom_charts/`)
- Agar live chart ke bajaye apni exact image post karni ho to image `custom_charts/` me rakhein aur set karein:
  ```env
  CHART_STYLE=custom_image
  ```
- Ya single image path / URL ke liye:
  ```env
  CUSTOM_CHART_IMAGE=custom_charts/my_chart.png
  ```

## 4. Test Kaise Karein
```bash
python main.py --dummy-style custom --coin BTC
python main.py --dummy-style custom:short_vip --coin ETH
```
