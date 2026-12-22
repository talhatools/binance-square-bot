"""Chart Generator: Creates authentic TradingView Pro and Binance App competitor-style charts."""
import os
import json
import random
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any
import itertools
import requests
import pandas as pd
import numpy as np
import matplotlib
# Headless server backend
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.patches as patches
import matplotlib.lines as lines
import matplotlib.font_manager as fm
import mplfinance as mpf
from src.technical_analysis import TradeSetup
from src.market_scanner import compute_rsi

logger = logging.getLogger(__name__)

BASE_PROJECT_DIR = Path(__file__).resolve().parent.parent
CUSTOM_CHART_STYLES_PATH = BASE_PROJECT_DIR / "custom_styles" / "chart_styles.json"
CUSTOM_CHARTS_DIR = BASE_PROJECT_DIR / "custom_charts"
CUSTOM_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def load_custom_chart_theme(theme_name: str = "default", custom_path: Optional[Path] = None) -> Dict[str, Any]:
    """Loads a user-defined chart theme dict from custom_styles/chart_styles.json."""
    path = Path(custom_path) if custom_path else CUSTOM_CHART_STYLES_PATH
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        theme = data.get(theme_name)
        if theme is None and theme_name != "default":
            theme = data.get("default")
        return theme if isinstance(theme, dict) else {}
    except Exception as exc:
        logger.warning(f"Failed to load custom chart theme from {path}: {exc}")
        return {}

# Register real Windows Segoe UI & Arial fonts
for font_file in ("segoeui.ttf", "segoeuib.ttf", "arial.ttf", "arialbd.ttf"):
    font_path = Path("C:/Windows/Fonts") / font_file
    if font_path.exists():
        try:
            fm.fontManager.addfont(str(font_path))
        except Exception:
            pass


def fmt_price(p: float, use_comma: bool = False) -> str:
    """Formats prices cleanly according to magnitude."""
    if p is None or np.isnan(p):
        return "0.00"
    if p >= 1000:
        res = f"{p:,.1f}"
    elif p >= 10:
        res = f"{p:,.2f}"
    elif p >= 1:
        res = f"{p:,.4f}"
    elif p >= 0.001:
        res = f"{p:,.5f}"
    else:
        res = f"{p:,.7f}"
    
    if use_comma:
        return res.replace(",", "X").replace(".", ",").replace("X", ".")
    return res


def fmt_compact_vol(v: float, use_comma: bool = False) -> str:
    """Format volume as 1.23B, 45.6M, 789K."""
    if v is None or np.isnan(v):
        return "0"
    if v >= 1_000_000_000:
        res = f"{v / 1_000_000_000:.2f}B"
    elif v >= 1_000_000:
        res = f"{v / 1_000_000:.2f}M"
    elif v >= 1_000:
        res = f"{v / 1_000:.1f}K"
    else:
        res = f"{v:.0f}"
    
    if use_comma:
        return res.replace(".", ",")
    return res


def draw_binance_watermark(ax, bg_color: str = "#1b1f27"):
    """Draws official subtle Binance diamond logo and wordmark in center of chart."""
    cx, cy = 0.39, 0.50
    # Central diamond
    d_center = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.036, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)
    # Inner cutout
    d_hole = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.017, orientation=0, transform=ax.transAxes, facecolor=bg_color, alpha=1.0)
    # Center mini diamond
    d_mid = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.008, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)

    # 4 satellite diamond points
    d_top = patches.RegularPolygon((cx, cy + 0.044), numVertices=4, radius=0.010, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)
    d_bot = patches.RegularPolygon((cx, cy - 0.044), numVertices=4, radius=0.010, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)
    d_left = patches.RegularPolygon((cx - 0.044, cy), numVertices=4, radius=0.010, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)
    d_right = patches.RegularPolygon((cx + 0.044, cy), numVertices=4, radius=0.010, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.040)

    for p in (d_center, d_hole, d_mid, d_top, d_bot, d_left, d_right):
        ax.add_patch(p)

    # BINANCE Text
    ax.text(
        cx + 0.065, cy, "BINANCE",
        transform=ax.transAxes,
        fontsize=24, fontweight="bold", color="#ffffff",
        alpha=0.040, ha="left", va="center", zorder=0,
    )


def draw_vector_toolbar(fig):
    """Draws authentic Binance drawing tool icons using vector shapes on far right."""
    tb_x = 0.966
    
    # Tool 1: Crosshair cursor (circle with cross)
    y1 = 0.810
    circle = patches.Circle((tb_x, y1), 0.006, transform=fig.transFigure, fill=False, edgecolor="#848e9c", linewidth=1.0)
    fig.patches.append(circle)
    line_h = lines.Line2D([tb_x - 0.009, tb_x + 0.009], [y1, y1], transform=fig.transFigure, color="#848e9c", linewidth=1.0)
    line_v = lines.Line2D([tb_x, tb_x], [y1 - 0.009, y1 + 0.009], transform=fig.transFigure, color="#848e9c", linewidth=1.0)
    fig.lines.extend([line_h, line_v])

    # Tool 2: Trendline (diagonal line with endpoints)
    y2 = 0.730
    tl = lines.Line2D([tb_x - 0.008, tb_x + 0.008], [y2 - 0.008, y2 + 0.008], transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    p1 = patches.Circle((tb_x - 0.008, y2 - 0.008), 0.002, transform=fig.transFigure, facecolor="#848e9c")
    p2 = patches.Circle((tb_x + 0.008, y2 + 0.008), 0.002, transform=fig.transFigure, facecolor="#848e9c")
    fig.lines.append(tl)
    fig.patches.extend([p1, p2])

    # Tool 3: Pitchfork / Fib (3 horizontal parallel tines)
    y3 = 0.650
    for dy in (-0.006, 0.0, 0.006):
        l = lines.Line2D([tb_x - 0.008, tb_x + 0.008], [y3 + dy, y3 + dy], transform=fig.transFigure, color="#848e9c", linewidth=1.1)
        fig.lines.append(l)
    v_stem = lines.Line2D([tb_x - 0.008, tb_x - 0.008], [y3 - 0.006, y3 + 0.006], transform=fig.transFigure, color="#848e9c", linewidth=1.1)
    fig.lines.append(v_stem)

    # Tool 4: Rectangle / Shapes
    y4 = 0.570
    rect = patches.Rectangle((tb_x - 0.008, y4 - 0.006), 0.016, 0.012, transform=fig.transFigure, fill=False, edgecolor="#848e9c", linewidth=1.2)
    fig.patches.append(rect)

    # Tool 5: Text Tool (T)
    y5 = 0.490
    fig.text(tb_x, y5, "T", fontsize=11, color="#848e9c", fontweight="bold", ha="center", va="center")

    # Tool 6: Ruler / Measure
    y6 = 0.410
    ruler = patches.Rectangle((tb_x - 0.008, y6 - 0.005), 0.016, 0.010, transform=fig.transFigure, fill=False, edgecolor="#848e9c", linewidth=1.1)
    fig.patches.append(ruler)
    for dx in (-0.004, 0.0, 0.004):
        rl = lines.Line2D([tb_x + dx, tb_x + dx], [y6 + 0.001, y6 + 0.005], transform=fig.transFigure, color="#848e9c", linewidth=0.8)
        fig.lines.append(rl)

    # Tool 7: Magnet (Horseshoe U shape)
    y7 = 0.330
    arc = patches.Arc((tb_x, y7), 0.014, 0.014, angle=0, theta1=180, theta2=360, transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    l_arm = lines.Line2D([tb_x - 0.007, tb_x - 0.007], [y7, y7 + 0.006], transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    r_arm = lines.Line2D([tb_x + 0.007, tb_x + 0.007], [y7, y7 + 0.006], transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    fig.patches.append(arc)
    fig.lines.extend([l_arm, r_arm])

    # Tool 8: Eye (Hide/Show)
    y8 = 0.250
    eye_top = patches.Arc((tb_x, y8 - 0.004), 0.018, 0.014, angle=0, theta1=30, theta2=150, transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    eye_bot = patches.Arc((tb_x, y8 + 0.004), 0.018, 0.014, angle=0, theta1=210, theta2=330, transform=fig.transFigure, color="#848e9c", linewidth=1.2)
    pupil = patches.Circle((tb_x, y8), 0.0025, transform=fig.transFigure, facecolor="#848e9c")
    fig.patches.extend([eye_top, eye_bot, pupil])

    # Tool 9: Trash Can
    y9 = 0.170
    bin_body = patches.Polygon([[tb_x - 0.006, y9 + 0.004], [tb_x + 0.006, y9 + 0.004], [tb_x + 0.005, y9 - 0.006], [tb_x - 0.005, y9 - 0.006]], transform=fig.transFigure, fill=False, edgecolor="#848e9c", linewidth=1.1)
    bin_lid = lines.Line2D([tb_x - 0.008, tb_x + 0.008], [y9 + 0.005, y9 + 0.005], transform=fig.transFigure, color="#848e9c", linewidth=1.3)
    fig.patches.append(bin_body)
    fig.lines.append(bin_lid)


class ChartGenerator:
    def __init__(
        self,
        output_dir: Path | str = "charts",
        watermark_text: str = "Talha Sniper",
        default_style: str = "cryptonexus",
        default_timeframe: str = "auto",
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.watermark_text = watermark_text
        self.default_style = default_style.lower()
        self.default_timeframe = default_timeframe.lower()
        self._style_cycle = itertools.cycle(["cryptonexus", "tradingview", "sada", "mobile", "competitor"])

    def _choose_best_timeframe(self, setup: TradeSetup, bars_count: int = 72) -> str:
        """
        Intelligently selects '1h' or '4h' based on which timeframe displays
        clearer, better-proportioned candles and R:R setup visibility.
        """
        has_4h = setup.df_4h is not None and not setup.df_4h.empty and len(setup.df_4h) >= 20
        has_1h = setup.df_1h is not None and not setup.df_1h.empty and len(setup.df_1h) >= 20

        if has_4h and not has_1h:
            return "4h"
        if has_1h and not has_4h:
            return "1h"
        if not has_4h and not has_1h:
            return "4h"

        def _score_tf(raw_df: pd.DataFrame) -> float:
            w = raw_df.tail(min(bars_count, len(raw_df)))
            hi = float(w["high"].max())
            lo = float(w["low"].min())
            span = hi - lo
            if span <= 0:
                return -999.0

            # 1. Candle body & wick visibility vs total vertical span (avoid tiny flat dots)
            candle_ranges = (w["high"] - w["low"]).median()
            body_ranges = (w["close"] - w["open"]).abs().median()
            visibility = (float(candle_ranges) / span) * 10.0 + (float(body_ranges) / span) * 12.0

            # 2. Setup R:R zone proportion vs chart vertical height
            score = visibility
            if setup.direction in ("LONG", "SHORT") and setup.target_price and setup.stop_loss:
                zone_span = abs(setup.target_price - setup.stop_loss)
                zone_ratio = zone_span / span
                if 0.20 <= zone_ratio <= 0.65:
                    score += 2.5
                elif 0.12 <= zone_ratio < 0.20:
                    score += 0.8
                elif zone_ratio < 0.12:
                    score -= 1.8  # R:R box too tiny on this timeframe
                elif zone_ratio > 0.90:
                    score -= 1.8  # R:R box compresses candles too much
            return score

        score_1h = _score_tf(setup.df_1h)
        score_4h = _score_tf(setup.df_4h)
        chosen = "1h" if score_1h > score_4h else "4h"
        logger.info(f"Smart timeframe selector for {setup.coin}: 1h={score_1h:.2f}, 4h={score_4h:.2f} -> chose '{chosen}'")
        return chosen

    def _resolve_custom_chart_image(self, setup: TradeSetup, custom_override: Optional[str] = None) -> Optional[Path]:
        """
        Resolves a user-supplied custom chart image:
        1. CUSTOM_CHART_IMAGE env/override (local file path or http/https URL)
        2. custom_charts/<COIN>.* (coin-specific image)
        3. custom_charts/default.* (single default image)
        4. Any image in custom_charts/ (rotates randomly)
        """
        raw = (custom_override if custom_override is not None else os.getenv("CUSTOM_CHART_IMAGE", "")).strip()
        if raw:
            if raw.startswith("http://") or raw.startswith("https://"):
                try:
                    resp = requests.get(raw, timeout=15)
                    resp.raise_for_status()
                    suffix = Path(raw.split("?")[0]).suffix.lower()
                    if suffix not in CUSTOM_IMAGE_EXTS:
                        suffix = ".png"
                    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                    out_file = self.output_dir / f"{setup.coin}_custom_image_{ts}{suffix}"
                    out_file.write_bytes(resp.content)
                    logger.info(f"Downloaded custom chart image from URL: {out_file}")
                    return out_file
                except Exception as exc:
                    logger.warning(f"Failed to download CUSTOM_CHART_IMAGE URL ({raw}): {exc}")
            else:
                local_path = Path(raw)
                if not local_path.is_absolute():
                    local_path = BASE_PROJECT_DIR / local_path
                if local_path.is_file() and local_path.suffix.lower() in CUSTOM_IMAGE_EXTS:
                    logger.info(f"Using custom chart image file: {local_path}")
                    return local_path
                logger.warning(f"CUSTOM_CHART_IMAGE path not found or unsupported: {local_path}")

        if CUSTOM_CHARTS_DIR.is_dir():
            files = [p for p in CUSTOM_CHARTS_DIR.iterdir() if p.is_file() and p.suffix.lower() in CUSTOM_IMAGE_EXTS]
            if files:
                coin_upper = setup.coin.upper()
                base_upper = coin_upper.replace("USDT", "")
                for candidate in files:
                    stem = candidate.stem.upper()
                    if stem in (coin_upper, base_upper):
                        logger.info(f"Using coin-specific custom chart image: {candidate}")
                        return candidate
                for candidate in files:
                    if candidate.stem.lower() == "default":
                        logger.info(f"Using default custom chart image: {candidate}")
                        return candidate
                picked = random.choice(files)
                logger.info(f"Using custom chart image from custom_charts/: {picked}")
                return picked
        return None

    def generate_chart(
        self,
        setup: TradeSetup,
        bars_count: Optional[int] = None,
        filename_prefix: Optional[str] = None,
        style: Optional[str] = None,
        timeframe: Optional[str] = None,
    ) -> Path:
        """
        Generates a chart according to requested or alternating style:
        - 'cryptonexus' / 'binance_pro' (Default: Clean 1:1 TradingView-in-Binance with Position Tool + Price-Range Arrow)
        - 'ai_researcher' (1:1 TradingView-in-Binance rotating 3 styles: Vertical Impulse Bar, Price-Range Box, Golden Zone + White Arrow)
        - 'custom' / 'custom:<name>' (User-defined JSON theme in custom_styles/chart_styles.json)
        - 'custom_image' (User-supplied static image from custom_charts/ or CUSTOM_CHART_IMAGE)
        - 'tradingview' (TradingView Pro dark style with RSI sub-panel)
        - 'sada' / 'clean' (Pure landscape Binance screenshot - NO lines, NO logo)
        - 'mobile' / 'binance_mobile' (Authentic Binance Mobile App portrait screenshot)
        - 'competitor' / 'binance' (Competitor landscape with trendlines, TP/SL levels, and watermark)
        - 'both' / 'alternate' (Alternates automatically on each post)
        """
        chosen_style = (style or self.default_style).strip().lower()
        raw_tf = (timeframe or getattr(self, "default_timeframe", "auto")).lower()

        if chosen_style in ("custom_image", "my_image", "static_image", "image"):
            custom_img = self._resolve_custom_chart_image(setup)
            if custom_img is not None:
                return custom_img
            logger.warning("custom_image requested but no image found in custom_charts/ or CUSTOM_CHART_IMAGE. Falling back to cryptonexus.")
            chosen_style = "cryptonexus"

        if chosen_style == "custom" or chosen_style.startswith("custom:"):
            theme_name = chosen_style.split(":", 1)[1].strip() if ":" in chosen_style else "default"
            theme = load_custom_chart_theme(theme_name)
            t_bars = bars_count or int(theme.get("bars_count", 38))
            t_tf = raw_tf if (timeframe and raw_tf not in ("auto", "smart", "adaptive")) else str(theme.get("timeframe", raw_tf)).lower()
            chosen_tf = self._choose_best_timeframe(setup, t_bars) if t_tf in ("auto", "smart", "adaptive") else t_tf
            return self._render_tv_binance_clean(
                setup, t_bars, filename_prefix, timeframe=chosen_tf, mode="custom", custom_theme=theme,
            )

        if chosen_style in ("both", "alternate", "auto", "mix"):
            chosen_style = next(self._style_cycle)

        eval_bars = bars_count or (38 if chosen_style in ("cryptonexus", "nexus", "tv_binance", "binance_pro", "ai_researcher", "researcher", "aicrypto") else 72)
        chosen_tf = self._choose_best_timeframe(setup, eval_bars) if raw_tf in ("auto", "smart", "adaptive") else raw_tf

        if chosen_style in ("cryptonexus", "nexus", "tv_binance", "binance_pro"):
            return self._render_tv_binance_clean(setup, bars_count or 38, filename_prefix, timeframe=chosen_tf, mode="cryptonexus")
        elif chosen_style in ("ai_researcher", "researcher", "aicrypto"):
            return self._render_tv_binance_clean(setup, bars_count or 38, filename_prefix, timeframe=chosen_tf, mode="ai_researcher")
        elif chosen_style in ("vegas", "binance_rsi"):
            return self._render_binance_pro_ema_rsi(setup, bars_count or 72, filename_prefix, timeframe=chosen_tf)
        elif chosen_style in ("mobile", "binance_mobile", "phone", "portrait"):
            return self._render_binance_mobile(setup, bars_count or 38, filename_prefix, timeframe=chosen_tf)
        elif chosen_style in ("sada", "clean", "binance_clean", "pure", "raw", "desktop", "sada_desktop"):
            return self._render_binance_app(setup, bars_count or 52, filename_prefix, clean=True, timeframe=chosen_tf)
        elif chosen_style in ("binance_app", "binance", "competitor", "binance_competitor", "markup", "app"):
            return self._render_binance_app(setup, bars_count or 52, filename_prefix, clean=False, timeframe=chosen_tf)
        else:
            return self._render_tradingview_pro(setup, bars_count or 70, filename_prefix, timeframe=chosen_tf)

    def _render_binance_mobile(
        self,
        setup: TradeSetup,
        bars_count: int = 38,
        filename_prefix: Optional[str] = None,
        timeframe: str = "4h",
    ) -> Path:
        """
        Renders authentic Binance Mobile App portrait screenshot (1024x2048, 1:2 ratio),
        matching real phone display (top status/header, big price + 24h stats, timeframe tabs,
        clean candlesticks with MA7/MA25, volume panel, and bottom Buy/Sell buttons).
        """
        is_4h = (timeframe.lower() == "4h")
        if is_4h and setup.df_4h is not None and not setup.df_4h.empty:
            full_df = setup.df_4h.copy()
        else:
            full_df = setup.df_1h.copy()

        full_df.rename(
            columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"},
            inplace=True,
        )

        effective_bars = min(bars_count, len(full_df))
        df = full_df.tail(effective_bars).copy()

        # Moving Averages on price candles
        ma7 = df["Close"].rolling(7, min_periods=2).mean()
        ma25 = df["Close"].rolling(25, min_periods=5).mean()

        # Volume MAs: MA5 (yellow) and MA10 (purple)
        vol_ma5 = df["Volume"].rolling(5, min_periods=2).mean()
        vol_ma10 = df["Volume"].rolling(10, min_periods=3).mean()

        # Binance Dark Colors
        bg_color = "#181a20"
        up_color = "#0ecb81"
        down_color = "#f6465d"
        text_color = "#eaecef"
        text_muted = "#848e9c"
        grid_color = "#22262e"

        mc = mpf.make_marketcolors(
            up=up_color,
            down=down_color,
            edge={"up": up_color, "down": down_color},
            wick={"up": up_color, "down": down_color},
            volume={"up": up_color, "down": down_color},
        )

        custom_style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor=bg_color,
            edgecolor=bg_color,
            figcolor=bg_color,
            gridcolor=grid_color,
            gridstyle="-",
            gridaxis="both",
            rc={
                "font.family": "sans-serif",
                "font.sans-serif": ["Segoe UI", "Arial", "sans-serif"],
                "font.size": 8.0,
                "text.color": text_muted,
                "axes.labelcolor": text_muted,
                "axes.edgecolor": grid_color,
                "xtick.color": text_muted,
                "ytick.color": text_muted,
                "grid.alpha": 0.5,
            },
        )

        add_plots = [
            mpf.make_addplot(ma7, color="#f0b90b", width=1.0, panel=0),
            mpf.make_addplot(ma25, color="#e040fb", width=1.0, panel=0),
            mpf.make_addplot(vol_ma5, color="#f0b90b", width=1.0, panel=1),
            mpf.make_addplot(vol_ma10, color="#9c27b0", width=1.0, panel=1),
        ]

        # Calculate y-limits with padding
        curr_p = setup.current_price
        min_p = df["Low"].min()
        max_p = df["High"].max()
        p_range = max_p - min_p if max_p > min_p else max_p * 0.05
        y_min = min_p - (p_range * 0.04)
        y_max = max_p + (p_range * 0.04)

        # Plot portrait figure (6.4 x 12.8 in = 1024 x 2048 px at 160 dpi)
        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            volume=True,
            addplot=add_plots,
            ylim=(y_min, y_max),
            returnfig=True,
            figsize=(6.4, 12.8),
            panel_ratios=(5.2, 1.0),
            tight_layout=False,
            ylabel="",
            ylabel_lower="",
        )

        main_ax = axlist[0]
        vol_ax = axlist[2]

        chart_left = 0.030
        chart_width = 0.935
        vol_bottom = 0.100
        vol_height = 0.095
        main_bottom = 0.210
        main_height = 0.635

        main_ax.set_position([chart_left, main_bottom, chart_width, main_height])
        vol_ax.set_position([chart_left, vol_bottom, chart_width, vol_height])

        for ax in (main_ax, vol_ax):
            ax.spines["top"].set_visible(False)
            ax.spines["left"].set_visible(False)
            ax.spines["bottom"].set_color(grid_color)
            ax.spines["right"].set_color(grid_color)
            ax.tick_params(axis="both", which="both", length=0)

        main_ax.yaxis.tick_right()
        main_ax.yaxis.set_label_position("right")
        vol_ax.yaxis.tick_right()
        vol_ax.yaxis.set_label_position("right")

        n_bars = len(df)
        main_ax.set_xlim(-0.5, n_bars + 3)
        vol_ax.set_xlim(-0.5, n_bars + 3)

        main_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_price(x, use_comma=True)))
        vol_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_compact_vol(x, use_comma=True)))

        # Timeline bar
        plt.setp(vol_ax.get_xticklabels(), visible=False)
        timeline_top = lines.Line2D([chart_left, chart_left + chart_width], [0.100, 0.100], transform=fig.transFigure, color=grid_color, linewidth=0.8)
        fig.lines.append(timeline_top)

        first_dt = df.index[0].strftime("%m-%d %H:%M")
        mid_dt = df.index[len(df) // 2].strftime("%m-%d %H:%M")
        last_dt = df.index[-1].strftime("%m-%d %H:%M")
        fig.text(0.12, 0.082, first_dt, color=text_muted, fontsize=7.5, ha="center", va="center")
        fig.text(0.50, 0.082, mid_dt, color=text_muted, fontsize=7.5, ha="center", va="center")
        fig.text(0.85, 0.082, last_dt, color=text_muted, fontsize=7.5, ha="center", va="center")

        # Top MA text inside main chart
        last_ma7 = ma7.iloc[-1] if not np.isnan(ma7.iloc[-1]) else curr_p
        last_ma25 = ma25.iloc[-1] if not np.isnan(ma25.iloc[-1]) else curr_p
        main_ax.text(
            0.015, 0.980, f"MA(7): {fmt_price(last_ma7, use_comma=True)}   ",
            transform=main_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="top"
        )
        main_ax.text(
            0.260, 0.980, f"MA(25): {fmt_price(last_ma25, use_comma=True)}",
            transform=main_ax.transAxes, color="#e040fb", fontsize=7.5, fontweight="bold", va="top"
        )

        # Signature Binance High & Low price ticks
        high_idx = int(df["High"].values.argmax())
        high_val = float(df["High"].iloc[high_idx])
        low_idx = int(df["Low"].values.argmin())
        low_val = float(df["Low"].iloc[low_idx])

        main_ax.text(
            high_idx, high_val, f"- {fmt_price(high_val, use_comma=True)}",
            color=text_color, fontsize=7.5, fontweight="bold", va="bottom", ha="left",
        )
        main_ax.text(
            low_idx, low_val, f"- {fmt_price(low_val, use_comma=True)}",
            color=text_color, fontsize=7.5, fontweight="bold", va="top", ha="left",
        )

        # Current Price Dotted Line & Pill
        main_ax.axhline(curr_p, color="#848e9c", linestyle="--", linewidth=0.8, alpha=0.8)
        main_ax.text(
            1.002, curr_p, f" {fmt_price(curr_p, use_comma=True)} ",
            transform=main_ax.get_yaxis_transform(),
            color="#ffffff", fontsize=7.5, fontweight="bold", va="center", ha="left",
            bbox=dict(boxstyle="round,pad=0.25", fc="#2b313a", ec="#848e9c", lw=0.8),
            zorder=10,
        )

        # Volume Panel Header
        base_sym = setup.coin.replace("USDT", "")
        last_vol = df["Volume"].iloc[-1]
        v_ma5 = vol_ma5.iloc[-1] if not np.isnan(vol_ma5.iloc[-1]) else last_vol
        v_ma10 = vol_ma10.iloc[-1] if not np.isnan(vol_ma10.iloc[-1]) else last_vol
        vol_ax.text(0.015, 1.05, f"VOL({base_sym}): {fmt_compact_vol(last_vol, use_comma=True)}   ", transform=vol_ax.transAxes, color=text_muted, fontsize=7.5, va="bottom")
        vol_ax.text(0.420, 1.05, f"MA(5): {fmt_compact_vol(v_ma5, use_comma=True)}", transform=vol_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="bottom")
        vol_ax.text(0.680, 1.05, f"MA(10): {fmt_compact_vol(v_ma10, use_comma=True)}", transform=vol_ax.transAxes, color="#9c27b0", fontsize=7.5, fontweight="bold", va="bottom")

        # Top Phone Status Bar (09:41)
        fig.text(0.045, 0.985, "09:41", color="#ffffff", fontsize=9.0, fontweight="bold")
        fig.text(0.955, 0.985, "●●●", color="#ffffff", fontsize=7.0, ha="right")

        # Mobile App Bar (y=0.955)
        fig.text(0.045, 0.955, "<", color=text_color, fontsize=13, fontweight="bold")
        fig.text(0.095, 0.955, f"{base_sym}USDT", color="#ffffff", fontsize=12.5, fontweight="bold")
        fig.text(
            0.315, 0.956, " Perp ", fontsize=7.0, color=text_muted, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="#2b313a", ec="none"),
        )
        fig.text(0.955, 0.955, "[ ]", color=text_muted, fontsize=10.0, ha="right")

        # Calculate 24h change & stats
        last_row = df.iloc[-1]
        prev_close = df.iloc[-2]["Close"] if len(df) > 1 else last_row["Close"]
        chg = ((last_row["Close"] - prev_close) / prev_close) * 100 if prev_close else 0
        price_color = up_color if chg >= 0 else down_color
        chg_sign = "+" if chg >= 0 else ""

        h_24h = df["High"].max()
        l_24h = df["Low"].min()
        tot_vol = df["Volume"].sum()
        tot_q_vol = tot_vol * curr_p

        # Big Price & Change (y=0.915)
        fig.text(0.045, 0.915, fmt_price(curr_p, use_comma=True), color=price_color, fontsize=17, fontweight="bold")
        fig.text(0.045, 0.890, f"≈${fmt_price(curr_p, use_comma=True)}  {chg_sign}{chg:.2f}%", color=price_color, fontsize=8.5, fontweight="bold")

        # Compact 24h Stats Block
        fig.text(0.550, 0.925, "24h High", fontsize=7.0, color=text_muted)
        fig.text(0.550, 0.908, fmt_price(h_24h, use_comma=True), fontsize=7.5, color=text_color, fontweight="bold")
        fig.text(0.770, 0.925, "24h Vol(USDT)", fontsize=7.0, color=text_muted)
        fig.text(0.770, 0.908, fmt_compact_vol(tot_q_vol, use_comma=True), fontsize=7.5, color=text_color, fontweight="bold")

        fig.text(0.550, 0.885, "24h Low", fontsize=7.0, color=text_muted)
        fig.text(0.550, 0.868, fmt_price(l_24h, use_comma=True), fontsize=7.5, color=text_color, fontweight="bold")
        fig.text(0.770, 0.885, f"24h Vol({base_sym})", fontsize=7.0, color=text_muted)
        fig.text(0.770, 0.868, fmt_compact_vol(tot_vol, use_comma=True), fontsize=7.5, color=text_color, fontweight="bold")

        # Timeframe Tabs (y=0.845)
        tabs = ["Line", "15m", "1h", "4h", "1D", "More v", "Depth"]
        active_tab = "4h" if timeframe.lower() == "4h" else "1h"
        x_cur = 0.045
        for t in tabs:
            is_act = (t.lower() == active_tab)
            c = "#ffffff" if is_act else text_muted
            wt = "bold" if is_act else "normal"
            fig.text(x_cur, 0.845, t, color=c, fontsize=8.0, fontweight=wt)
            if is_act:
                ind = lines.Line2D([x_cur, x_cur + 0.040], [0.838, 0.838], transform=fig.transFigure, color="#f0b90b", linewidth=2.0)
                fig.lines.append(ind)
            x_cur += 0.125

        # Bottom Mobile Action Bar (y=0.020 to 0.065)
        fig.text(0.045, 0.040, "Alerts    Margin", color=text_muted, fontsize=7.5, va="center")
        rect_buy = patches.FancyBboxPatch(
            (0.440, 0.018), 0.245, 0.044,
            boxstyle="round,pad=0.005,rounding_size=0.015",
            transform=fig.transFigure, facecolor="#0ecb81", edgecolor="none"
        )
        rect_sell = patches.FancyBboxPatch(
            (0.710, 0.018), 0.245, 0.044,
            boxstyle="round,pad=0.005,rounding_size=0.015",
            transform=fig.transFigure, facecolor="#f6465d", edgecolor="none"
        )
        fig.patches.extend([rect_buy, rect_sell])
        fig.text(0.562, 0.040, "Buy / Long", color="#ffffff", fontsize=8.5, fontweight="bold", ha="center", va="center")
        fig.text(0.832, 0.040, "Sell / Short", color="#ffffff", fontsize=8.5, fontweight="bold", ha="center", va="center")

        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        prefix = filename_prefix or setup.coin
        output_file = self.output_dir / f"{prefix}_mobile_{timestamp_str}.png"

        fig.savefig(output_file, dpi=160, facecolor=bg_color, edgecolor="none")
        plt.close(fig)
        logger.info(f"Generated Binance Mobile App screenshot: {output_file}")
        return output_file

    def _render_binance_app(
        self,
        setup: TradeSetup,
        bars_count: int = 52,
        filename_prefix: Optional[str] = None,
        clean: bool = False,
        timeframe: str = "4h",
    ) -> Path:
        """
        Renders Binance App Futures (Perpetual) screenshot style:
        - clean=True: Bilkul sada Binance screenshot (NO lines, NO logo, pure live candles & stats)
        - clean=False: Competitor style (trendline, projection arrow, entry box, TP/SL levels, subtle watermark)
        """
        is_4h = (timeframe.lower() == "4h")
        if is_4h and setup.df_4h is not None and not setup.df_4h.empty:
            full_df = setup.df_4h.copy()
        else:
            full_df = setup.df_1h.copy()

        full_df.rename(
            columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"},
            inplace=True,
        )

        effective_bars = min(bars_count, len(full_df))
        df = full_df.tail(effective_bars).copy()

        # Moving Averages on price candles (standard Binance app: MA7 yellow, MA25 purple)
        ma7 = df["Close"].rolling(7, min_periods=2).mean()
        ma25 = df["Close"].rolling(25, min_periods=5).mean()

        # Volume MAs: MA5 (yellow) and MA10 (purple)
        vol_ma5 = df["Volume"].rolling(5, min_periods=2).mean()
        vol_ma10 = df["Volume"].rolling(10, min_periods=3).mean()

        # Binance Dark Colors (exact RGB 32, 38, 48 from competitor screenshots)
        bg_color = "#202630"
        up_color = "#0ecb81"
        down_color = "#f6465d"
        text_color = "#eaecef"
        text_muted = "#848e9c"
        grid_color = "#28303d"

        mc = mpf.make_marketcolors(
            up=up_color,
            down=down_color,
            edge={"up": up_color, "down": down_color},
            wick={"up": up_color, "down": down_color},
            volume={"up": up_color, "down": down_color},
        )

        custom_style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor=bg_color,
            edgecolor=bg_color,
            figcolor=bg_color,
            gridcolor=grid_color,
            gridstyle="-",
            gridaxis="both",
            rc={
                "font.family": "sans-serif",
                "font.sans-serif": ["Segoe UI", "Arial", "sans-serif"],
                "font.size": 8.5,
                "text.color": text_muted,
                "axes.labelcolor": text_muted,
                "axes.edgecolor": grid_color,
                "xtick.color": text_muted,
                "ytick.color": text_muted,
                "grid.alpha": 0.5,
            },
        )

        add_plots = [
            mpf.make_addplot(ma7, color="#f0b90b", width=1.0, panel=0),
            mpf.make_addplot(ma25, color="#e040fb", width=1.0, panel=0),
            mpf.make_addplot(vol_ma5, color="#f0b90b", width=1.1, panel=1),
            mpf.make_addplot(vol_ma10, color="#9c27b0", width=1.1, panel=1),
        ]

        # Calculate y-limits with padding
        curr_p = setup.current_price
        all_prices = [df["Low"].min(), df["High"].max(), curr_p]
        if not clean:
            if setup.target_price and not np.isnan(setup.target_price):
                all_prices.append(setup.target_price)
            if setup.stop_loss and not np.isnan(setup.stop_loss):
                all_prices.append(setup.stop_loss)
            if setup.support_level > 0:
                all_prices.append(setup.support_level)
            if setup.resistance_level > 0:
                all_prices.append(setup.resistance_level)

        min_p = min(all_prices)
        max_p = max(all_prices)
        p_range = max_p - min_p if max_p > min_p else max_p * 0.1
        y_min = min_p - (p_range * 0.08)
        y_max = max_p + (p_range * 0.08)

        # Plot figure in authentic 2.15:1 mobile landscape ratio (matching real phone screens)
        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            volume=True,
            addplot=add_plots,
            ylim=(y_min, y_max),
            returnfig=True,
            figsize=(12.8, 6.0),
            panel_ratios=(3.8, 1.0),
            tight_layout=False,
            ylabel="",
            ylabel_lower="",
        )

        main_ax = axlist[0]
        vol_ax = axlist[2]

        # Explicitly position main_ax and vol_ax to eliminate empty black voids on left and bottom!
        chart_left = 0.020
        chart_width = 0.940 if clean else 0.895
        chart_bottom = 0.045
        vol_height = 0.130
        gap = 0.018
        main_bottom = chart_bottom + vol_height + gap
        main_height = 0.835 - main_bottom

        main_ax.set_position([chart_left, main_bottom, chart_width, main_height])
        vol_ax.set_position([chart_left, chart_bottom, chart_width, vol_height])

        for ax in (main_ax, vol_ax):
            ax.spines["top"].set_visible(False)
            ax.spines["left"].set_visible(True)
            ax.spines["left"].set_color(grid_color)
            ax.spines["bottom"].set_color(grid_color)
            ax.spines["right"].set_color(grid_color)
            ax.tick_params(axis="both", which="both", length=0)

        main_ax.yaxis.tick_right()
        main_ax.yaxis.set_label_position("right")
        vol_ax.yaxis.tick_right()
        vol_ax.yaxis.set_label_position("right")

        n_bars = len(df)
        extra_bars = 4 if clean else 7
        main_ax.set_xlim(-0.5, n_bars + extra_bars)
        vol_ax.set_xlim(-0.5, n_bars + extra_bars)

        # Format price scale
        main_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_price(x, use_comma=True)))
        vol_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_compact_vol(x, use_comma=True)))

        # Sleek bottom date timeline bar matching competitor
        plt.setp(vol_ax.get_xticklabels(), visible=False)
        timeline_top = lines.Line2D([chart_left, chart_left + chart_width], [0.045, 0.045], transform=fig.transFigure, color=grid_color, linewidth=1.0)
        timeline_bot = lines.Line2D([chart_left, chart_left + chart_width], [0.012, 0.012], transform=fig.transFigure, color=grid_color, linewidth=0.8)
        fig.lines.extend([timeline_top, timeline_bot])

        first_dt = df.index[0].strftime("%Y-%m-%d %H:%M")
        mid_dt = df.index[len(df) // 2].strftime("%Y-%m-%d %H:%M")
        fig.text(0.24, 0.024, first_dt, color=text_muted, fontsize=8.0, ha="center", va="center")
        fig.text(0.60, 0.024, mid_dt, color=text_muted, fontsize=8.0, ha="center", va="center")

        # Subtle Binance watermark logo (Only on competitor style, skipped on clean/sada)
        if not clean:
            draw_binance_watermark(main_ax)

        # Price Moving Average Legend on top left of main chart
        last_ma7 = ma7.iloc[-1] if not np.isnan(ma7.iloc[-1]) else curr_p
        last_ma25 = ma25.iloc[-1] if not np.isnan(ma25.iloc[-1]) else curr_p
        main_ax.text(
            0.010, 0.970, f"MA(7): {fmt_price(last_ma7, use_comma=True)}   ",
            transform=main_ax.transAxes, color="#f0b90b", fontsize=8.0, fontweight="bold", va="top"
        )
        main_ax.text(
            0.150, 0.970, f"MA(25): {fmt_price(last_ma25, use_comma=True)}",
            transform=main_ax.transAxes, color="#e040fb", fontsize=8.0, fontweight="bold", va="top"
        )

        # Signature Binance High & Low price ticks
        high_idx = int(df["High"].values.argmax())
        high_val = float(df["High"].iloc[high_idx])
        low_idx = int(df["Low"].values.argmin())
        low_val = float(df["Low"].iloc[low_idx])

        main_ax.text(
            high_idx, high_val, f"- {fmt_price(high_val, use_comma=True)}",
            color=text_color, fontsize=8.5, fontweight="bold", va="bottom", ha="left",
        )
        main_ax.text(
            low_idx, low_val, f"- {fmt_price(low_val, use_comma=True)}",
            color=text_color, fontsize=8.5, fontweight="bold", va="top", ha="left",
        )

        # Current Price Dotted Line & Pill
        main_ax.axhline(curr_p, color="#848e9c", linestyle="--", linewidth=0.8, alpha=0.8)
        main_ax.text(
            1.002, curr_p, f" {fmt_price(curr_p, use_comma=True)} ",
            transform=main_ax.get_yaxis_transform(),
            color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
            bbox=dict(boxstyle="round,pad=0.25", fc="#2b313a", ec="#848e9c", lw=0.8),
            zorder=10,
        )

        # Realistic Trader Drawing Overlay (Only on competitor style, skipped on clean/sada)
        if not clean:
            if setup.direction == "SHORT":
                peak_x = high_idx
                peak_y = high_val
                curr_x = n_bars - 1

                # Natural resistance trendline across highs
                main_ax.plot([peak_x, curr_x + 5], [peak_y, curr_p * 0.995], color="#f6465d", linewidth=1.5, alpha=0.9, zorder=5)

                if setup.support_level > 0:
                    main_ax.hlines(setup.support_level, peak_x, curr_x + 7, colors="#0ecb81", linestyles="-", linewidths=1.0, alpha=0.6)

                # Smooth trader projection path curving down to target
                arrow_start_x = curr_x
                arrow_start_y = curr_p
                arrow_end_x = curr_x + 6
                arrow_end_y = setup.target_price

                arrow = patches.FancyArrowPatch(
                    (arrow_start_x, arrow_start_y),
                    (arrow_end_x, arrow_end_y),
                    arrowstyle="-|>",
                    mutation_scale=13,
                    color="#f6465d",
                    linewidth=1.8,
                    linestyle="-",
                    zorder=7,
                )
                main_ax.add_patch(arrow)

                # Target & Invalidation rounded pills on right axis matching real Binance App
                main_ax.axhline(setup.stop_loss, color="#f6465d", linestyle="-", linewidth=0.9, alpha=0.85)
                main_ax.text(
                    1.002, setup.stop_loss, f" {fmt_price(setup.stop_loss, use_comma=True)} ",
                    transform=main_ax.get_yaxis_transform(),
                    color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#f6465d", ec="none"),
                    zorder=10,
                )
                main_ax.axhline(setup.target_price, color="#0ecb81", linestyle="-", linewidth=0.9, alpha=0.85)
                main_ax.text(
                    1.002, setup.target_price, f" {fmt_price(setup.target_price, use_comma=True)} ",
                    transform=main_ax.get_yaxis_transform(),
                    color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#0ecb81", ec="none"),
                    zorder=10,
                )
            elif setup.direction == "LONG":
                box_start = max(0, n_bars - 20)
                box_end = n_bars + 2
                box_low = df["Low"].iloc[box_start:].min()
                box_high = curr_p * 1.006

                rect = patches.Rectangle(
                    (box_start, box_low), box_end - box_start, box_high - box_low,
                    linewidth=1.3, edgecolor="#0ecb81", facecolor="#0ecb8118", zorder=3
                )
                main_ax.add_patch(rect)

                arrow_start_x = n_bars - 1
                arrow_start_y = curr_p
                arrow_end_x = n_bars + 6
                arrow_end_y = setup.target_price

                arrow = patches.FancyArrowPatch(
                    (arrow_start_x, arrow_start_y),
                    (arrow_end_x, arrow_end_y),
                    arrowstyle="-|>",
                    mutation_scale=13,
                    color="#0ecb81",
                    linewidth=1.8,
                    linestyle="-",
                    zorder=7,
                )
                main_ax.add_patch(arrow)

                main_ax.axhline(setup.stop_loss, color="#f6465d", linestyle="-", linewidth=0.9, alpha=0.85)
                main_ax.text(
                    1.002, setup.stop_loss, f" {fmt_price(setup.stop_loss, use_comma=True)} ",
                    transform=main_ax.get_yaxis_transform(),
                    color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#f6465d", ec="none"),
                    zorder=10,
                )
                main_ax.axhline(setup.target_price, color="#0ecb81", linestyle="-", linewidth=0.9, alpha=0.85)
                main_ax.text(
                    1.002, setup.target_price, f" {fmt_price(setup.target_price, use_comma=True)} ",
                    transform=main_ax.get_yaxis_transform(),
                    color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#0ecb81", ec="none"),
                    zorder=10,
                )

        # Volume Panel Header with exact multi-colored MA values like competitor screenshots
        base_sym = setup.coin.replace("USDT", "")
        last_vol = df["Volume"].iloc[-1]
        last_q_vol = last_vol * curr_p
        v_ma5 = vol_ma5.iloc[-1] if not np.isnan(vol_ma5.iloc[-1]) else last_vol
        v_ma10 = vol_ma10.iloc[-1] if not np.isnan(vol_ma10.iloc[-1]) else last_vol

        vol_ax.text(0.010, 1.05, f"VOL({base_sym}): {fmt_compact_vol(last_vol, use_comma=True)}   VOL(USDT): {fmt_compact_vol(last_q_vol, use_comma=True)}   ", transform=vol_ax.transAxes, color=text_muted, fontsize=8, va="bottom")
        vol_ax.text(0.330, 1.05, f"MA(5): {fmt_compact_vol(v_ma5, use_comma=True)}", transform=vol_ax.transAxes, color="#f0b90b", fontsize=8, fontweight="bold", va="bottom")
        vol_ax.text(0.460, 1.05, f"MA(10): {fmt_compact_vol(v_ma10, use_comma=True)}", transform=vol_ax.transAxes, color="#9c27b0", fontsize=8, fontweight="bold", va="bottom")

        # Top Header (Binance App Title Bar)
        last_row = df.iloc[-1]
        prev_close = df.iloc[-2]["Close"] if len(df) > 1 else last_row["Close"]
        chg = ((last_row["Close"] - prev_close) / prev_close) * 100 if prev_close else 0
        price_color = up_color if chg >= 0 else down_color
        chg_sign = "+" if chg >= 0 else ""

        # Menu icon (3 crisp lines) aligned with left
        for dy in (-0.005, 0.0, 0.005):
            m_line = lines.Line2D([0.020, 0.032], [0.948 + dy, 0.948 + dy], transform=fig.transFigure, color=text_color, linewidth=1.8)
            fig.lines.append(m_line)

        fig.text(0.040, 0.944, f"{base_sym}USDT", fontsize=13, color="#ffffff", fontweight="bold")
        fig.text(
            0.130, 0.946, " Perp ", fontsize=7.5, color=text_muted, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="#2b313a", ec="none"),
        )

        fig.text(0.180, 0.945, fmt_price(curr_p, use_comma=True), fontsize=14, color=price_color, fontweight="bold")
        fig.text(
            0.180, 0.916, f"${fmt_price(curr_p, use_comma=True)}  {chg_sign}{chg:.2f}%",
            fontsize=8.5, color=price_color, fontweight="bold"
        )

        h_24h = df["High"].max()
        l_24h = df["Low"].min()
        tot_vol = df["Volume"].sum()
        tot_q_vol = tot_vol * curr_p

        # 5 Stats Columns
        fig.text(0.310, 0.944, "Mark Price", fontsize=7.5, color=text_muted)
        fig.text(0.310, 0.918, fmt_price(curr_p, use_comma=True), fontsize=8.0, color=text_color, fontweight="bold")

        fig.text(0.390, 0.944, "24h High", fontsize=7.5, color=text_muted)
        fig.text(0.390, 0.918, fmt_price(h_24h, use_comma=True), fontsize=8.0, color=text_color, fontweight="bold")

        fig.text(0.465, 0.944, "24h Low", fontsize=7.5, color=text_muted)
        fig.text(0.465, 0.918, fmt_price(l_24h, use_comma=True), fontsize=8.0, color=text_color, fontweight="bold")

        fig.text(0.540, 0.944, f"24h Vol({base_sym})", fontsize=7.5, color=text_muted)
        fig.text(0.540, 0.918, fmt_compact_vol(tot_vol, use_comma=True), fontsize=8.0, color=text_color, fontweight="bold")

        fig.text(0.635, 0.944, "24h Vol(USDT)", fontsize=7.5, color=text_muted)
        fig.text(0.635, 0.918, fmt_compact_vol(tot_q_vol, use_comma=True), fontsize=8.0, color=text_color, fontweight="bold")

        # Close icon ✕
        x_c, y_c, d = 0.965, 0.946, 0.005
        l1 = lines.Line2D([x_c - d, x_c + d], [y_c - d, y_c + d], transform=fig.transFigure, color=text_muted, linewidth=1.5)
        l2 = lines.Line2D([x_c - d, x_c + d], [y_c + d, y_c - d], transform=fig.transFigure, color=text_muted, linewidth=1.5)
        fig.lines.extend([l1, l2])

        # Timeframe Selector Tab Bar aligned with chart left (0.020)
        tf_tabs = ["Time", "5m", "15m", "30m", "1h", "4h", "1d", "1w", "More v"]
        active_tf = "4h" if timeframe.lower() == "4h" else "1h"
        x_cursor = 0.020
        for tab in tf_tabs:
            is_active = (tab.lower() == active_tf)
            t_color = "#ffffff" if is_active else text_muted
            font_wt = "bold" if is_active else "normal"
            fig.text(x_cursor, 0.865, tab, fontsize=8.5, color=t_color, fontweight=font_wt)
            x_cursor += 0.075 if "More" in tab else 0.060

        fullscreen_x = 0.945 if clean else 0.875
        fig.text(fullscreen_x, 0.865, "[ ]", fontsize=8.5, color=text_muted)

        # Draw Vector Toolbar on Far Right (Only for competitor style)
        if not clean:
            draw_vector_toolbar(fig)

        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        prefix = filename_prefix or setup.coin
        style_suffix = "sada" if clean else "binance"
        output_file = self.output_dir / f"{prefix}_{style_suffix}_{timestamp_str}.png"

        fig.savefig(output_file, dpi=160, facecolor=bg_color, edgecolor="none")
        plt.close(fig)
        logger.info(f"Generated Binance App chart ({style_suffix}): {output_file}")
        return output_file

    def _render_tradingview_pro(
        self,
        setup: TradeSetup,
        bars_count: int = 70,
        filename_prefix: Optional[str] = None,
        timeframe: str = "4h",
    ) -> Path:
        """
        Renders the TradingView Pro dark-theme chart with RSI(14) panel,
        EMA lines, and TradingView Position Tool (4H timeframe by default).
        """
        base_sym = setup.coin.replace("USDT", "")
        is_4h = (timeframe.lower() == "4h")
        if is_4h and setup.df_4h is not None and not setup.df_4h.empty:
            full_df = setup.df_4h.copy()
            tf_label = "4H"
        else:
            full_df = setup.df_1h.copy()
            tf_label = "1H"

        full_df.rename(
            columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"},
            inplace=True,
        )

        full_ma20 = full_df["Close"].rolling(20, min_periods=5).mean()
        full_ma50 = full_df["Close"].rolling(50, min_periods=10).mean()
        full_rsi = compute_rsi(full_df["Close"], 14)

        effective_bars = min(bars_count, len(full_df))
        df = full_df.tail(effective_bars).copy()
        ma20 = full_ma20.tail(effective_bars)
        ma50 = full_ma50.tail(effective_bars)
        rsi = full_rsi.tail(effective_bars)

        curr_ma20 = full_ma20.iloc[-1] if not np.isnan(full_ma20.iloc[-1]) else setup.ma20_1h
        curr_ma50 = full_ma50.iloc[-1] if not np.isnan(full_ma50.iloc[-1]) else setup.ma50_1h
        curr_rsi = full_rsi.iloc[-1] if not np.isnan(full_rsi.iloc[-1]) else setup.rsi_1h

        bg_color = "#131722"
        grid_color = "#1e222d"
        up_color = "#089981"
        down_color = "#f23645"
        ma20_color = "#f0b90b"
        ma50_color = "#2962ff"
        rsi_line_color = "#9353d3"

        mc = mpf.make_marketcolors(
            up=up_color,
            down=down_color,
            edge={"up": up_color, "down": down_color},
            wick={"up": up_color, "down": down_color},
            volume={"up": "#08998140", "down": "#f2364540"},
        )

        custom_style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor=bg_color,
            edgecolor=bg_color,
            figcolor=bg_color,
            gridcolor=grid_color,
            gridstyle="-",
            gridaxis="both",
            rc={
                "font.family": "sans-serif",
                "font.sans-serif": ["Segoe UI", "Arial", "sans-serif"],
                "font.size": 8.5,
                "text.color": "#d1d4dc",
                "axes.labelcolor": "#787b86",
                "axes.edgecolor": "#2a2e39",
                "xtick.color": "#787b86",
                "ytick.color": "#787b86",
                "grid.alpha": 0.4,
            },
        )

        add_plots = []
        if ma20.dropna().size > 0:
            add_plots.append(mpf.make_addplot(ma20, color=ma20_color, width=1.3, panel=0))
        if ma50.dropna().size > 0:
            add_plots.append(mpf.make_addplot(ma50, color=ma50_color, width=1.3, panel=0))

        add_plots.append(mpf.make_addplot(rsi, color=rsi_line_color, width=1.4, panel=1, ylabel="RSI (14)"))

        all_prices = [df["Low"].min(), df["High"].max()]
        if setup.direction in ("LONG", "SHORT"):
            if setup.stop_loss and not np.isnan(setup.stop_loss):
                all_prices.append(setup.stop_loss)
            if setup.target_price and not np.isnan(setup.target_price):
                all_prices.append(setup.target_price)
        if setup.support_level > 0:
            all_prices.append(setup.support_level)
        if setup.resistance_level > 0:
            all_prices.append(setup.resistance_level)

        min_p = min(all_prices)
        max_p = max(all_prices)
        p_range = max_p - min_p if max_p > min_p else max_p * 0.1
        y_min = min_p - (p_range * 0.04)
        y_max = max_p + (p_range * 0.06)

        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            addplot=add_plots,
            ylim=(y_min, y_max),
            returnfig=True,
            figsize=(13.0, 7.2),
            panel_ratios=(3.5, 1.1),
            tight_layout=False,
            ylabel="",
            ylabel_lower="",
        )

        main_ax = axlist[0]
        rsi_ax = axlist[2]

        # Hide any secondary/extra twin axes created by mplfinance
        for ax in axlist:
            if ax not in (main_ax, rsi_ax):
                ax.set_visible(False)

        # Explicitly position axes to eliminate empty black voids on left and footer!
        chart_left = 0.020
        chart_width = 0.895
        chart_bottom = 0.050
        rsi_height = 0.150
        gap = 0.035
        main_bottom = chart_bottom + rsi_height + gap
        main_height = 0.880 - main_bottom

        main_ax.set_position([chart_left, main_bottom, chart_width, main_height])
        rsi_ax.set_position([chart_left, chart_bottom, chart_width, rsi_height])

        for ax in (main_ax, rsi_ax):
            ax.spines["top"].set_visible(False)
            ax.spines["left"].set_visible(True)
            ax.spines["left"].set_color("#2a2e39")
            ax.spines["bottom"].set_color("#2a2e39")
            ax.spines["right"].set_color("#2a2e39")
            ax.tick_params(axis="both", which="both", length=3, color="#2a2e39")

        main_ax.yaxis.tick_right()
        main_ax.yaxis.set_label_position("right")
        rsi_ax.yaxis.tick_right()
        rsi_ax.yaxis.set_label_position("right")
        rsi_ax.set_ylim(15, 85)
        rsi_ax.set_yticks([30, 50, 70])

        if max_p >= 1000:
            main_ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.1f"))
        elif max_p >= 10:
            main_ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.2f"))
        elif max_p >= 1:
            main_ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.4f"))
        else:
            main_ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.6f"))

        n_bars = len(df)
        extra_bars = 9
        main_ax.set_xlim(-0.5, n_bars + extra_bars)
        rsi_ax.set_xlim(-0.5, n_bars + extra_bars)

        plt.setp(rsi_ax.get_xticklabels(), rotation=0, horizontalalignment="center")
        rsi_ax.axhline(70, color="#f23645", linestyle="--", linewidth=0.9, alpha=0.55)
        rsi_ax.axhline(50, color="#787b86", linestyle=":", linewidth=0.8, alpha=0.35)
        rsi_ax.axhline(30, color="#089981", linestyle="--", linewidth=0.9, alpha=0.55)
        rsi_ax.axhspan(30, 70, color="#9353d3", alpha=0.08, zorder=0)

        if setup.support_level > 0:
            main_ax.axhline(setup.support_level, color="#089981", linestyle="--", linewidth=1.0, alpha=0.55)
            main_ax.text(
                0.01, setup.support_level, f"Support {fmt_price(setup.support_level)}",
                transform=main_ax.get_yaxis_transform(),
                color="#089981", fontsize=8, va="bottom",
            )

        if setup.resistance_level > 0:
            main_ax.axhline(setup.resistance_level, color="#f23645", linestyle="--", linewidth=1.0, alpha=0.55)
            main_ax.text(
                0.01, setup.resistance_level, f"Resistance {fmt_price(setup.resistance_level)}",
                transform=main_ax.get_yaxis_transform(),
                color="#f23645", fontsize=8, va="bottom",
            )

        # Signature TradingView Large Background Watermark
        main_ax.text(
            0.50, 0.53, f"{base_sym}USDT · {tf_label}",
            transform=main_ax.transAxes,
            fontsize=42, fontweight="heavy",
            color="#ffffff", alpha=0.038,
            ha="center", va="center", zorder=0,
        )
        main_ax.text(
            0.50, 0.39, f"{self.watermark_text.upper()}",
            transform=main_ax.transAxes,
            fontsize=24, fontweight="bold",
            color="#ffffff", alpha=0.048,
            ha="center", va="center", zorder=0,
        )

        if setup.direction in ("LONG", "SHORT"):
            box_start = max(0, n_bars - 6)
            box_end = n_bars + 6
            x_coords = np.arange(box_start, box_end + 1)

            curr_p = setup.current_price
            tp_p = setup.target_price
            sl_p = setup.stop_loss

            if setup.direction == "LONG":
                tp_pct = ((tp_p - curr_p) / curr_p) * 100 if curr_p else 0
                sl_pct = ((curr_p - sl_p) / curr_p) * 100 if curr_p else 0
                main_ax.fill_between(x_coords, curr_p, tp_p, color="#089981", alpha=0.22, zorder=2)
                main_ax.fill_between(x_coords, curr_p, sl_p, color="#f23645", alpha=0.22, zorder=2)
            else:
                tp_pct = ((curr_p - tp_p) / curr_p) * 100 if curr_p else 0
                sl_pct = ((sl_p - curr_p) / curr_p) * 100 if curr_p else 0
                main_ax.fill_between(x_coords, curr_p, tp_p, color="#089981", alpha=0.22, zorder=2)
                main_ax.fill_between(x_coords, curr_p, sl_p, color="#f23645", alpha=0.22, zorder=2)

            # Solid boundary lines for official TradingView Position Tool
            main_ax.hlines(tp_p, box_start, box_end, colors="#089981", linestyles="-", linewidths=1.6, zorder=4)
            main_ax.hlines(curr_p, box_start, box_end, colors="#ffffff", linestyles="--", linewidths=1.2, zorder=4)
            main_ax.hlines(sl_p, box_start, box_end, colors="#f23645", linestyles="-", linewidths=1.6, zorder=4)

            # Circular anchor point on position tool (like real TradingView)
            main_ax.scatter([box_start], [curr_p], color="#ffffff", s=35, zorder=8, edgecolors="#131722", linewidths=1.0)

            mid_x = (box_start + box_end) / 2
            main_ax.text(
                mid_x, curr_p, f"  Risk/Reward: {setup.risk_reward:.1f}  ",
                color="#ffffff", fontsize=8.0, fontweight="bold", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="#1e222d", ec="#2a2e39", lw=1),
                zorder=7,
            )

            tp_sign = "+" if setup.direction == "LONG" else "-"
            sl_sign = "-" if setup.direction == "LONG" else "+"

            # In-box target & stop labels
            main_ax.text(
                box_start + 0.3, tp_p, f" Target: {fmt_price(tp_p)} ({tp_sign}{tp_pct:.1f}%)",
                color="#089981", fontsize=7.5, fontweight="bold", va="bottom" if setup.direction == "LONG" else "top",
                zorder=7,
            )
            main_ax.text(
                box_start + 0.3, sl_p, f" Stop: {fmt_price(sl_p)} ({sl_sign}{sl_pct:.1f}%)",
                color="#f23645", fontsize=7.5, fontweight="bold", va="top" if setup.direction == "LONG" else "bottom",
                zorder=7,
            )

            # Right axis rounded pills matching TradingView
            main_ax.text(
                1.002, tp_p, f" {fmt_price(tp_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="round,pad=0.25", fc="#089981", ec="none"),
                zorder=9,
            )
            main_ax.text(
                1.002, curr_p, f" {fmt_price(curr_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#131722", fontsize=8.5, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="round,pad=0.25", fc="#eaecef", ec="none"),
                zorder=9,
            )
            main_ax.text(
                1.002, sl_p, f" {fmt_price(sl_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#ffffff", fontsize=8.5, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="round,pad=0.25", fc="#f23645", ec="none"),
                zorder=9,
            )

        base_sym = setup.coin.replace("USDT", "")
        last_row = df.iloc[-1]
        prev_close = df.iloc[-2]["Close"] if len(df) > 1 else last_row["Close"]
        chg = ((last_row["Close"] - prev_close) / prev_close) * 100 if prev_close else 0
        chg_color = up_color if chg >= 0 else down_color

        fig.text(chart_left, 0.958, f"{base_sym}/USDT · {tf_label} · BINANCE", fontsize=13, fontweight="bold", color="#ffffff")
        
        if setup.direction in ("LONG", "SHORT"):
            dir_color = up_color if setup.direction == "LONG" else down_color
            fig.text(
                0.235, 0.958, f"● {setup.direction} SETUP",
                fontsize=10, fontweight="bold", color=dir_color,
                bbox=dict(boxstyle="round,pad=0.25", fc=f"{dir_color}25", ec=dir_color, lw=0.8),
            )
        else:
            fig.text(
                0.235, 0.958, "● CONSOLIDATION / NEUTRAL",
                fontsize=10, fontweight="bold", color="#f0b90b",
                bbox=dict(boxstyle="round,pad=0.25", fc="#f0b90b25", ec="#f0b90b", lw=0.8),
            )

        fig.text(
            0.915, 0.958, f"{self.watermark_text.upper()}",
            fontsize=10, fontweight="bold", color="#f0b90b", ha="right",
            bbox=dict(boxstyle="round,pad=0.3", fc="#1e222d", ec="#f0b90b50", lw=1),
        )

        ohlc_str = f"O {fmt_price(last_row['Open'])}   H {fmt_price(last_row['High'])}   L {fmt_price(last_row['Low'])}   C {fmt_price(last_row['Close'])}   {chg:+.2f}%"
        fig.text(chart_left, 0.925, ohlc_str, fontsize=8.5, color=chg_color, fontweight="bold")

        ind_str = f"EMA(20): {fmt_price(curr_ma20)}   EMA(50): {fmt_price(curr_ma50)}   RSI(14): {curr_rsi:.1f}"
        fig.text(0.380, 0.925, ind_str, fontsize=8.5, color="#787b86", fontweight="bold")

        fig.text(chart_left, main_bottom - 0.022, f"Relative Strength Index (14) · {curr_rsi:.1f}", fontsize=8, color="#9353d3", fontweight="bold")

        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        prefix = filename_prefix or setup.coin
        output_file = self.output_dir / f"{prefix}_tv_{tf_label.lower()}_{timestamp_str}.png"

        fig.savefig(
            output_file,
            dpi=160,
            facecolor=bg_color,
            edgecolor="none",
        )
        plt.close(fig)
        logger.info(f"Generated TradingView Pro chart: {output_file}")
        return output_file

    def _render_binance_pro_ema_rsi(
        self,
        setup: TradeSetup,
        bars_count: int = 72,
        filename_prefix: Optional[str] = None,
        timeframe: str = "4h",
    ) -> Path:
        """
        Renders an authentic, clutter-free Binance Futures Pro chart:
        - Adaptive timeframe ('1h' or '4h' highlighted active)
        - Crisp thick Binance candlesticks (width=0.68) with subtle BINANCE center watermark
        - EMA34/EMA89 shaded Vegas ribbon + EMA200 + clean MA/EMA legend
        - Clean translucent Risk/Reward zone next to live candle (zero clutter text)
        - Multi-RSI (6/12/24) + Volume (MA5/MA10) + Right indicator sidebar
        - Authentic 24h stats in top header + clean top-right close X
        """
        is_4h = (timeframe.lower() == "4h")
        if is_4h and setup.df_4h is not None and not setup.df_4h.empty:
            full_df = setup.df_4h.copy()
            active_tf = "4h"
        else:
            full_df = setup.df_1h.copy()
            active_tf = "1h"

        full_df.rename(
            columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"},
            inplace=True,
        )

        # Calculate all indicators across full history BEFORE slicing visible window
        full_ma7 = full_df["Close"].rolling(7, min_periods=1).mean()
        full_ma25 = full_df["Close"].rolling(25, min_periods=1).mean()
        full_ma99 = full_df["Close"].rolling(99, min_periods=1).mean()

        full_ema34 = full_df["Close"].ewm(span=34, adjust=False).mean()
        full_ema89 = full_df["Close"].ewm(span=89, adjust=False).mean()
        full_ema200 = full_df["Close"].ewm(span=200, adjust=False).mean()

        full_rsi6 = compute_rsi(full_df["Close"], 6).fillna(50.0)
        full_rsi12 = compute_rsi(full_df["Close"], 12).fillna(50.0)
        full_rsi24 = compute_rsi(full_df["Close"], 24).fillna(50.0)

        full_vol_ma5 = full_df["Volume"].rolling(5, min_periods=1).mean()
        full_vol_ma10 = full_df["Volume"].rolling(10, min_periods=1).mean()

        effective_bars = min(bars_count, len(full_df))
        df = full_df.tail(effective_bars).copy()
        ma7 = full_ma7.tail(effective_bars)
        ma25 = full_ma25.tail(effective_bars)
        ma99 = full_ma99.tail(effective_bars)
        ema34 = full_ema34.tail(effective_bars)
        ema89 = full_ema89.tail(effective_bars)
        ema200 = full_ema200.tail(effective_bars)
        rsi6 = full_rsi6.tail(effective_bars)
        rsi12 = full_rsi12.tail(effective_bars)
        rsi24 = full_rsi24.tail(effective_bars)
        vol_ma5 = full_vol_ma5.tail(effective_bars)
        vol_ma10 = full_vol_ma10.tail(effective_bars)

        bg_color = "#1b1f27"
        up_color = "#0ecb81"
        down_color = "#f6465d"
        text_color = "#eaecef"
        text_muted = "#848e9c"
        grid_color = "#252b36"

        mc = mpf.make_marketcolors(
            up=up_color,
            down=down_color,
            edge={"up": up_color, "down": down_color},
            wick={"up": up_color, "down": down_color},
        )

        custom_style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor=bg_color,
            edgecolor=bg_color,
            figcolor=bg_color,
            gridcolor=grid_color,
            gridstyle="-",
            gridaxis="both",
            rc={
                "font.family": "sans-serif",
                "font.sans-serif": ["Segoe UI", "Arial", "sans-serif"],
                "font.size": 8.0,
                "text.color": text_muted,
                "axes.labelcolor": text_muted,
                "axes.edgecolor": grid_color,
                "xtick.color": text_muted,
                "ytick.color": text_muted,
                "grid.alpha": 0.45,
            },
        )

        vol_colors = [
            up_color if c >= o else down_color
            for o, c in zip(df["Open"].values, df["Close"].values)
        ]

        add_plots = [
            mpf.make_addplot(ema34, color="#2196f3", width=1.0, panel=0),
            mpf.make_addplot(ema89, color="#e91e63", width=1.0, panel=0),
            mpf.make_addplot(ema200, color="#f0b90b", width=1.1, panel=0),
            mpf.make_addplot(rsi6, color="#f0b90b", width=1.0, panel=1),
            mpf.make_addplot(rsi12, color="#e040fb", width=1.0, panel=1),
            mpf.make_addplot(rsi24, color="#7e57c2", width=1.0, panel=1),
            mpf.make_addplot(df["Volume"], type="bar", color=vol_colors, width=0.65, panel=2),
            mpf.make_addplot(vol_ma5, color="#f0b90b", width=0.95, panel=2),
            mpf.make_addplot(vol_ma10, color="#9c27b0", width=0.95, panel=2),
        ]

        curr_p = setup.current_price
        all_prices = [
            df["Low"].min(), df["High"].max(), curr_p,
            float(ema34.min()), float(ema34.max()),
            float(ema89.min()), float(ema89.max()),
        ]
        # Keep EMA200 inside frame when reasonably close to candles (avoid squeezing candles flat)
        if float(ema200.max()) <= df["High"].max() * 1.15:
            all_prices.append(float(ema200.max()))
        if float(ema200.min()) >= df["Low"].min() * 0.85:
            all_prices.append(float(ema200.min()))

        if setup.direction in ("LONG", "SHORT"):
            if setup.target_price and not np.isnan(setup.target_price):
                all_prices.append(setup.target_price)
            if setup.stop_loss and not np.isnan(setup.stop_loss):
                all_prices.append(setup.stop_loss)

        min_p = min(all_prices)
        max_p = max(all_prices)
        p_range = max_p - min_p if max_p > min_p else max_p * 0.1
        y_min = min_p - (p_range * 0.12)
        y_max = max_p + (p_range * 0.22)

        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            volume=False,
            addplot=add_plots,
            ylim=(y_min, y_max),
            update_width_config=dict(candle_linewidth=1.0, candle_width=0.68),
            returnfig=True,
            figsize=(12.8, 6.4),
            panel_ratios=(4.0, 1.0, 1.0),
            tight_layout=False,
            ylabel="",
            ylabel_lower="",
        )

        main_ax = axlist[0]
        rsi_ax = axlist[2]
        vol_ax = axlist[4]

        for ax in axlist:
            if ax not in (main_ax, rsi_ax, vol_ax):
                ax.set_visible(False)

        # Clean stacked geometry matching authentic Binance Desktop proportions
        chart_left = 0.015
        chart_width = 0.855
        chart_bottom = 0.052
        vol_height = 0.120
        gap_1 = 0.028
        rsi_bottom = chart_bottom + vol_height + gap_1
        rsi_height = 0.115
        gap_2 = 0.026
        main_bottom = rsi_bottom + rsi_height + gap_2
        main_height = 0.835 - main_bottom

        main_ax.set_position([chart_left, main_bottom, chart_width, main_height])
        rsi_ax.set_position([chart_left, rsi_bottom, chart_width, rsi_height])
        vol_ax.set_position([chart_left, chart_bottom, chart_width, vol_height])

        for ax in (main_ax, rsi_ax, vol_ax):
            ax.spines["top"].set_visible(False)
            ax.spines["left"].set_visible(True)
            ax.spines["left"].set_color(grid_color)
            ax.spines["bottom"].set_color(grid_color)
            ax.spines["right"].set_color(grid_color)
            ax.tick_params(axis="both", which="both", length=0)
            ax.yaxis.tick_right()
            ax.yaxis.set_label_position("right")

        n_bars = len(df)
        extra_bars = 10
        main_ax.set_xlim(-0.5, n_bars + extra_bars)
        rsi_ax.set_xlim(-0.5, n_bars + extra_bars)
        vol_ax.set_xlim(-0.5, n_bars + extra_bars)

        # Clean Price & Volume formatters
        main_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_price(x, use_comma=False)))
        vol_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_compact_vol(x, use_comma=False)))

        # Multi-RSI axis formatting (clean 30 / 70 zone)
        rsi_ax.set_ylim(5, 102)
        rsi_ax.set_yticks([30, 70])
        rsi_ax.axhline(70, color="#848e9c", linestyle=":", linewidth=0.7, alpha=0.35)
        rsi_ax.axhline(30, color="#848e9c", linestyle=":", linewidth=0.7, alpha=0.35)
        rsi_ax.axhspan(30, 70, color="#9353d3", alpha=0.05, zorder=0)

        # Clean bottom date timeline (leaving bottom-right clear for Binance Square auto-watermark)
        plt.setp(main_ax.get_xticklabels(), visible=False)
        plt.setp(rsi_ax.get_xticklabels(), visible=False)
        plt.setp(vol_ax.get_xticklabels(), visible=False)

        timeline_top = lines.Line2D([chart_left, chart_left + chart_width], [0.050, 0.050], transform=fig.transFigure, color=grid_color, linewidth=0.9)
        fig.lines.append(timeline_top)
        if n_bars >= 2:
            first_dt = df.index[0].strftime("%Y-%m-%d %H:%M")
            mid_dt = df.index[n_bars // 2].strftime("%Y-%m-%d %H:%M")
            last_dt = df.index[-1].strftime("%Y-%m-%d %H:%M")
            fig.text(0.16, 0.026, first_dt, color=text_muted, fontsize=8.0, ha="center", va="center")
            fig.text(0.46, 0.026, mid_dt, color=text_muted, fontsize=8.0, ha="center", va="center")
            fig.text(0.75, 0.026, last_dt, color=text_muted, fontsize=8.0, ha="center", va="center")

        # Shaded EMA34-EMA89 Vegas Ribbon Band
        x_idx = np.arange(n_bars)
        main_ax.fill_between(x_idx, ema34.values, ema89.values, color="#29b6f6", alpha=0.16, zorder=1)

        # 2-Line MA & EMA Legend inside top-left of main panel (clean headroom above lines)
        l_ma7 = ma7.iloc[-1] if not np.isnan(ma7.iloc[-1]) else curr_p
        l_ma25 = ma25.iloc[-1] if not np.isnan(ma25.iloc[-1]) else curr_p
        l_ma99 = ma99.iloc[-1] if not np.isnan(ma99.iloc[-1]) else curr_p
        l_ema34 = ema34.iloc[-1] if not np.isnan(ema34.iloc[-1]) else curr_p
        l_ema89 = ema89.iloc[-1] if not np.isnan(ema89.iloc[-1]) else curr_p
        l_ema200 = ema200.iloc[-1] if not np.isnan(ema200.iloc[-1]) else curr_p

        legend_bbox = dict(boxstyle="square,pad=0.12", fc=bg_color, ec="none", alpha=0.82)
        main_ax.text(0.010, 0.980, f"MA(7): {fmt_price(l_ma7)}", transform=main_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)
        main_ax.text(0.145, 0.980, f"MA(25): {fmt_price(l_ma25)}", transform=main_ax.transAxes, color="#e040fb", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)
        main_ax.text(0.285, 0.980, f"MA(99): {fmt_price(l_ma99)}", transform=main_ax.transAxes, color="#9c27b0", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)

        main_ax.text(0.010, 0.930, f"EMA34: {fmt_price(l_ema34)}", transform=main_ax.transAxes, color="#2196f3", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)
        main_ax.text(0.145, 0.930, f"EMA89: {fmt_price(l_ema89)}", transform=main_ax.transAxes, color="#e91e63", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)
        main_ax.text(0.285, 0.930, f"EMA200: {fmt_price(l_ema200)}", transform=main_ax.transAxes, color="#ff9800", fontsize=7.5, fontweight="bold", va="top", bbox=legend_bbox, zorder=11)

        # Clean High & Low Swing Price Ticks on candles
        high_idx = int(df["High"].values.argmax())
        high_val = float(df["High"].iloc[high_idx])
        low_idx = int(df["Low"].values.argmin())
        low_val = float(df["Low"].iloc[low_idx])

        main_ax.text(high_idx, high_val, f" {fmt_price(high_val)}", color=text_color, fontsize=7.8, fontweight="bold", va="bottom", ha="center")
        main_ax.text(low_idx, low_val, f" {fmt_price(low_val)}", color=text_color, fontsize=7.8, fontweight="bold", va="top", ha="center")

        # Clean Risk/Reward Zone Box after latest candle (NO clutter text labels!)
        if setup.direction in ("LONG", "SHORT"):
            box_start = n_bars + 0.6
            box_end = n_bars + 8.5
            x_coords = np.array([box_start, box_end])

            tp_p = setup.target_price
            sl_p = setup.stop_loss

            main_ax.fill_between(x_coords, curr_p, tp_p, color=up_color, alpha=0.22, zorder=2)
            main_ax.fill_between(x_coords, curr_p, sl_p, color=down_color, alpha=0.20, zorder=2)

        # Dashed white current price line + crisp white-bordered price pill ONLY
        main_ax.axhline(curr_p, color="#9ba3b0", linestyle="--", linewidth=0.85, alpha=0.80, zorder=4)
        main_ax.text(
            1.002, curr_p, f" {fmt_price(curr_p)} ",
            transform=main_ax.get_yaxis_transform(),
            color="#ffffff", fontsize=8.0, fontweight="bold", va="center", ha="left",
            bbox=dict(boxstyle="round,pad=0.22", fc=bg_color, ec="#eaecef", lw=0.9),
            zorder=10,
        )

        # Multi-RSI Header inside rsi_ax
        l_rsi6 = float(rsi6.iloc[-1])
        l_rsi12 = float(rsi12.iloc[-1])
        l_rsi24 = float(rsi24.iloc[-1])
        rsi_ax.text(0.010, 1.03, f"RSI(6): {l_rsi6:.2f}", transform=rsi_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="bottom")
        rsi_ax.text(0.130, 1.03, f"RSI(12): {l_rsi12:.2f}", transform=rsi_ax.transAxes, color="#e040fb", fontsize=7.5, fontweight="bold", va="bottom")
        rsi_ax.text(0.255, 1.03, f"RSI(24): {l_rsi24:.2f}", transform=rsi_ax.transAxes, color="#7e57c2", fontsize=7.5, fontweight="bold", va="bottom")

        # Volume Header inside vol_ax
        last_vol = float(df["Volume"].iloc[-1])
        v_ma5 = float(vol_ma5.iloc[-1]) if not np.isnan(vol_ma5.iloc[-1]) else last_vol
        v_ma10 = float(vol_ma10.iloc[-1]) if not np.isnan(vol_ma10.iloc[-1]) else last_vol
        vol_ax.text(0.010, 1.03, f"Vol: {fmt_compact_vol(last_vol, use_comma=False)}", transform=vol_ax.transAxes, color=text_muted, fontsize=7.5, va="bottom")
        vol_ax.text(0.130, 1.03, f"MA(5): {fmt_compact_vol(v_ma5, use_comma=False)}", transform=vol_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="bottom")
        vol_ax.text(0.255, 1.03, f"MA(10): {fmt_compact_vol(v_ma10, use_comma=False)}", transform=vol_ax.transAxes, color="#9c27b0", fontsize=7.5, fontweight="bold", va="bottom")

        # Top Binance Futures Header (Authentic 24h stats, zero extra badges on right!)
        base_sym = setup.coin.replace("USDT", "")
        bars_24h = 6 if active_tf == "4h" else 24
        df_24h = full_df.tail(min(bars_24h, len(full_df)))
        open_24h = float(df_24h["Open"].iloc[0])
        chg = ((curr_p - open_24h) / open_24h) * 100 if open_24h else 0
        price_color = up_color if chg >= 0 else down_color
        chg_sign = "+" if chg >= 0 else ""

        for dy in (-0.005, 0.0, 0.005):
            m_line = lines.Line2D([0.015, 0.027], [0.948 + dy, 0.948 + dy], transform=fig.transFigure, color=text_color, linewidth=1.6)
            fig.lines.append(m_line)

        fig.text(0.036, 0.944, f"{base_sym}USDT", fontsize=13, color="#ffffff", fontweight="bold")
        fig.text(0.125, 0.946, " Perp ", fontsize=7.5, color=text_muted, fontweight="bold", bbox=dict(boxstyle="round,pad=0.2", fc="#2b313a", ec="none"))
        fig.text(0.175, 0.945, fmt_price(curr_p), fontsize=13.5, color=price_color, fontweight="bold")
        fig.text(0.175, 0.916, f"${fmt_price(curr_p)}  {chg_sign}{chg:.2f}%", fontsize=8.5, color=price_color, fontweight="bold")

        h_24h = float(df_24h["High"].max())
        l_24h = float(df_24h["Low"].min())
        tot_vol = float(df_24h["Volume"].sum())
        tot_q_vol = tot_vol * curr_p

        fig.text(0.305, 0.944, "Mark Price", fontsize=7.5, color=text_muted)
        fig.text(0.305, 0.918, fmt_price(curr_p), fontsize=8.0, color=text_color, fontweight="bold")
        fig.text(0.385, 0.944, "24h High", fontsize=7.5, color=text_muted)
        fig.text(0.385, 0.918, fmt_price(h_24h), fontsize=8.0, color=text_color, fontweight="bold")
        fig.text(0.460, 0.944, "24h Low", fontsize=7.5, color=text_muted)
        fig.text(0.460, 0.918, fmt_price(l_24h), fontsize=8.0, color=text_color, fontweight="bold")
        fig.text(0.535, 0.944, f"24h Vol({base_sym})", fontsize=7.5, color=text_muted)
        fig.text(0.535, 0.918, fmt_compact_vol(tot_vol, use_comma=False), fontsize=8.0, color=text_color, fontweight="bold")
        fig.text(0.630, 0.944, "24h Vol(USDT)", fontsize=7.5, color=text_muted)
        fig.text(0.630, 0.918, fmt_compact_vol(tot_q_vol, use_comma=False), fontsize=8.0, color=text_color, fontweight="bold")

        # Clean Close icon X ONLY on top right
        x_c, y_c, d = 0.968, 0.946, 0.005
        fig.lines.extend([
            lines.Line2D([x_c - d, x_c + d], [y_c - d, y_c + d], transform=fig.transFigure, color=text_muted, linewidth=1.4),
            lines.Line2D([x_c - d, x_c + d], [y_c + d, y_c - d], transform=fig.transFigure, color=text_muted, linewidth=1.4),
        ])

        # Timeframe Bar (dynamic active_tf: 1h or 4h highlighted white!)
        tf_tabs = ["Time", "5m", "15m", "30m", "1h", "4h", "1d", "1w", "More v"]
        x_cursor = 0.015
        for tab in tf_tabs:
            is_act = (tab.lower() == active_tf)
            fig.text(x_cursor, 0.865, tab, fontsize=8.5, color="#ffffff" if is_act else text_muted, fontweight="bold" if is_act else "normal")
            x_cursor += 0.075 if "More" in tab else 0.072

        fig.text(0.865, 0.865, "[ ]", fontsize=8.5, color=text_muted)
        # Small vector edit/draw icon at top-right of timeframe bar
        ed_x, ed_y = 0.968, 0.870
        fig.patches.append(patches.Rectangle((ed_x - 0.006, ed_y - 0.007), 0.012, 0.014, transform=fig.transFigure, fill=False, edgecolor=text_muted, linewidth=1.0))
        fig.lines.append(lines.Line2D([ed_x - 0.002, ed_x + 0.007], [ed_y - 0.002, ed_y + 0.009], transform=fig.transFigure, color=text_muted, linewidth=1.2))

        # Right Sidebar Indicator Selector (MA, EMA, BOLL, SAR, AVL, SUPER, VOL)
        sb_x = 0.968
        fig.lines.append(lines.Line2D([0.938, 0.938], [0.050, 0.850], transform=fig.transFigure, color=grid_color, linewidth=0.9))
        side_items = [
            ("MA", 0.745, True),
            ("EMA", 0.675, True),
            ("BOLL", 0.605, False),
            ("SAR", 0.535, False),
            ("AVL", 0.465, False),
            ("SUPER", 0.395, False),
            ("VOL", 0.215, True),
        ]
        for label, sy, is_sel in side_items:
            fig.text(sb_x, sy, label, fontsize=8.0, color="#ffffff" if is_sel else text_muted, fontweight="bold" if is_sel else "normal", ha="center")

        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        prefix = filename_prefix or setup.coin
        output_file = self.output_dir / f"{prefix}_cryptonexus_{active_tf}_{timestamp_str}.png"

        fig.savefig(output_file, dpi=160, facecolor=bg_color, edgecolor="none")
        plt.close(fig)
        logger.info(f"Generated Clean Pro EMA/RSI ({active_tf}) chart: {output_file}")
        return output_file

    def _render_tv_binance_clean(
        self,
        setup: TradeSetup,
        bars_count: int = 38,
        filename_prefix: Optional[str] = None,
        timeframe: str = "4h",
        mode: str = "cryptonexus",
        visual_variant: Optional[str] = None,
        custom_theme: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """
        Renders an authentic 1:1 (or custom 16:9) TradingView-in-Binance chart.
        - mode='cryptonexus': Clean 1:1 TV-in-Binance chart with Position Tool + Price-Range Arrow Box.
        - mode='ai_researcher': Rotates across AI Researcher's 3 signature styles
          (Position Tool + Vertical Impulse Bar, Price-Range Arrow Box, or Golden Zone + White Arrow),
          with yellow dashed key liquidity level and smart Y-axis pill collision guard.
        - mode='custom': Applies user JSON theme from custom_styles/chart_styles.json.
        """
        theme = custom_theme or {}
        is_custom = (mode == "custom")
        is_4h = (timeframe.lower() == "4h")
        if is_4h and setup.df_4h is not None and not setup.df_4h.empty:
            full_df = setup.df_4h.copy()
            active_tf = "4h"
        else:
            full_df = setup.df_1h.copy()
            active_tf = "1h"

        full_df.rename(
            columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"},
            inplace=True,
        )

        effective_bars = min(bars_count, len(full_df))
        df = full_df.tail(effective_bars).copy()

        bg_color = str(theme.get("bg_color", "#131722"))
        grid_color = str(theme.get("grid_color", "#1e222d"))
        up_color = str(theme.get("up_color", "#089981"))
        down_color = str(theme.get("down_color", "#f23645"))
        text_color = str(theme.get("text_color", "#eaecef"))
        text_muted = str(theme.get("text_muted", "#787b86"))
        yellow_line_color = str(theme.get("yellow_line_color", "#e5c400"))
        custom_arrow_color = str(theme.get("arrow_color", "#2962ff"))
        aspect_str = str(theme.get("aspect", "1:1")).strip()
        figsize = (10.6, 6.0) if aspect_str == "16:9" else (7.6, 7.6)

        mc = mpf.make_marketcolors(
            up=up_color,
            down=down_color,
            edge={"up": up_color, "down": down_color},
            wick={"up": up_color, "down": down_color},
        )

        custom_style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor=bg_color,
            edgecolor=bg_color,
            figcolor=bg_color,
            gridcolor=grid_color,
            gridstyle="-",
            gridaxis="both",
            rc={
                "font.family": "sans-serif",
                "font.sans-serif": ["Segoe UI", "Arial", "sans-serif"],
                "font.size": 9.5,
                "text.color": text_color,
                "axes.labelcolor": text_muted,
                "axes.edgecolor": grid_color,
                "xtick.color": text_muted,
                "ytick.color": text_muted,
                "grid.alpha": 0.55,
            },
        )

        curr_p = setup.current_price
        all_prices = [df["Low"].min(), df["High"].max(), curr_p]
        if setup.direction in ("LONG", "SHORT"):
            if setup.target_price and not np.isnan(setup.target_price):
                all_prices.append(setup.target_price)
            if setup.stop_loss and not np.isnan(setup.stop_loss):
                all_prices.append(setup.stop_loss)

        min_p = min(all_prices)
        max_p = max(all_prices)
        p_range = max_p - min_p if max_p > min_p else max_p * 0.1
        y_min = min_p - (p_range * 0.12)
        y_max = max_p + (p_range * 0.24)  # Extra top space for pair title & measure badge

        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            volume=False,
            ylim=(y_min, y_max),
            update_width_config=dict(candle_linewidth=1.3, candle_width=0.62),
            returnfig=True,
            figsize=figsize,
            tight_layout=False,
            ylabel="",
        )

        main_ax = axlist[0]
        for ax in axlist[1:]:
            ax.set_visible(False)

        # Clean 1:1 mobile-first layout
        chart_left = 0.015
        chart_bottom = 0.075
        chart_width = 0.855
        chart_height = 0.840
        main_ax.set_position([chart_left, chart_bottom, chart_width, chart_height])

        main_ax.spines["top"].set_visible(False)
        main_ax.spines["left"].set_visible(False)
        main_ax.spines["bottom"].set_color(grid_color)
        main_ax.spines["right"].set_color(grid_color)
        main_ax.tick_params(axis="both", which="both", length=0)
        main_ax.yaxis.tick_right()
        main_ax.yaxis.set_label_position("right")
        main_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_price(x, use_comma=False)))
        plt.setp(main_ax.get_yticklabels(), fontsize=9.5, color=text_muted, fontweight="bold")
        plt.setp(main_ax.get_xticklabels(), visible=False)

        n_bars = len(df)
        extra_bars = 15
        main_ax.set_xlim(-0.8, n_bars + extra_bars)

        # Top Toolbar (Binance TradingView embed style)
        tf_tabs = ["Time", "15m", "1h", "4h", "1D", "More v"]
        x_cursor = 0.045
        for tab in tf_tabs:
            is_act = (tab.lower() == active_tf)
            fig.text(
                x_cursor, 0.955, tab,
                fontsize=10.5, color="#ffffff" if is_act else text_muted,
                fontweight="bold" if is_act else "normal", va="center",
            )
            x_cursor += 0.110 if "More" in tab else 0.115

        # Top-right subtle toolbar icons (vector shapes, zero missing glyphs)
        # 1. Line chart icon
        ix1, iy = 0.785, 0.955
        fig.lines.extend([
            lines.Line2D([ix1 - 0.012, ix1 - 0.004, ix1 + 0.004, ix1 + 0.012], [iy - 0.006, iy + 0.006, iy - 0.002, iy + 0.008], transform=fig.transFigure, color=text_color, linewidth=1.4),
        ])
        # 2. Sliders / indicator bars icon
        ix2 = 0.865
        for dy in (-0.006, 0.0, 0.006):
            fig.lines.append(lines.Line2D([ix2 - 0.011, ix2 + 0.011], [iy + dy, iy + dy], transform=fig.transFigure, color=text_color, linewidth=1.2))
        # 3. 2x2 grid icon
        ix3 = 0.940
        for dx_g in (-0.007, 0.003):
            for dy_g in (-0.007, 0.003):
                fig.patches.append(patches.Rectangle((ix3 + dx_g, iy + dy_g), 0.007, 0.007, transform=fig.transFigure, fill=False, edgecolor=text_color, linewidth=1.1))

        # Horizontal divider under toolbar
        fig.lines.append(lines.Line2D([0.0, 1.0], [0.922, 0.922], transform=fig.transFigure, color=grid_color, linewidth=1.0))

        is_researcher = (mode == "ai_researcher")
        base_sym = setup.coin.replace("USDT", "")
        bars_24h = 6 if active_tf == "4h" else 24
        df_24h = full_df.tail(min(bars_24h, len(full_df)))
        open_24h = float(df_24h["Open"].iloc[0])
        diff_24h = curr_p - open_24h
        pct_24h = (diff_24h / open_24h) * 100 if open_24h else 0.0
        chg_color = up_color if diff_24h >= 0 else down_color
        chg_sign = "+" if diff_24h >= 0 else ""

        title_text = (
            str(theme.get("title_format", "{BASE}USDT · Binance")).replace("{BASE}", base_sym).replace("{COIN}", setup.coin)
            if is_custom
            else (
                f"{base_sym}USDT · Binance"
                if (not is_researcher or base_sym in ("BTC", "ETH"))
                else f"{base_sym}USDT Last Price · Binance"
            )
        )
        fig.text(0.040, 0.878, title_text, fontsize=14.5 if is_researcher else 15.0, color=text_color, fontweight="bold", va="center")
        fig.text(
            0.040, 0.838,
            f"{fmt_price(curr_p)}  {chg_sign}{fmt_price(abs(diff_24h)) if diff_24h >= 0 else '-' + fmt_price(abs(diff_24h))} ({chg_sign}{pct_24h:.2f}%)",
            fontsize=11.0, color=chg_color, fontweight="bold", va="center",
        )

        # Clean top-right mini buttons ([↓] and [⛶]) matching screenshot
        show_buttons = bool(theme.get("show_buttons", False)) if is_custom else (not is_researcher)
        if show_buttons:
            btn1 = patches.FancyBboxPatch((0.725, 0.848), 0.052, 0.050, boxstyle="round,pad=0.004,rounding_size=0.010", transform=fig.transFigure, facecolor="#1e222d", edgecolor="#2a2e39", linewidth=0.9)
            fig.patches.append(btn1)
            fig.lines.extend([
                lines.Line2D([0.751, 0.751], [0.863, 0.883], transform=fig.transFigure, color=text_color, linewidth=1.4),
                lines.Line2D([0.744, 0.751, 0.758], [0.870, 0.862, 0.870], transform=fig.transFigure, color=text_color, linewidth=1.4),
            ])
            btn2 = patches.FancyBboxPatch((0.790, 0.848), 0.052, 0.050, boxstyle="round,pad=0.004,rounding_size=0.010", transform=fig.transFigure, facecolor="#eaecef", edgecolor="none")
            fig.patches.append(btn2)
            cx_b, cy_b = 0.816, 0.873
            bw, bh = 0.010, 0.009
            fig.lines.extend([
                lines.Line2D([cx_b - bw, cx_b - bw + 0.005], [cy_b + bh, cy_b + bh], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b - bw, cx_b - bw], [cy_b + bh, cy_b + bh - 0.005], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b + bw - 0.005, cx_b + bw], [cy_b + bh, cy_b + bh], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b + bw, cx_b + bw], [cy_b + bh, cy_b + bh - 0.005], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b - bw, cx_b - bw + 0.005], [cy_b - bh, cy_b - bh], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b - bw, cx_b - bw], [cy_b - bh, cy_b - bh + 0.005], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b + bw - 0.005, cx_b + bw], [cy_b - bh, cy_b - bh], transform=fig.transFigure, color="#131722", linewidth=1.6),
                lines.Line2D([cx_b + bw, cx_b + bw], [cy_b - bh, cy_b - bh + 0.005], transform=fig.transFigure, color="#131722", linewidth=1.6),
            ])

        pill_positions = []
        y_span = (y_max - y_min) if (y_max > y_min) else (curr_p * 0.1)

        # Official TradingView Position Tool + Directional Annotations
        if setup.direction in ("LONG", "SHORT"):
            is_long = (setup.direction == "LONG")
            box_start = max(0, n_bars - 3)
            box_end = n_bars + 7.5
            tp_p = setup.target_price
            sl_p = setup.stop_loss

            # In AI Researcher mode, anchor entry cleanly when slightly offset from curr_p
            entry_p = curr_p
            if is_researcher:
                cand_entry = setup.entry_low if is_long else setup.entry_high
                if cand_entry and not np.isnan(cand_entry):
                    if abs(curr_p - cand_entry) / y_span >= 0.055 and ((is_long and cand_entry < tp_p) or ((not is_long) and cand_entry > tp_p)):
                        entry_p = cand_entry

            x_coords = np.array([box_start, box_end])
            show_position_box = bool(theme.get("show_position_box", True)) if is_custom else True
            if show_position_box:
                main_ax.fill_between(x_coords, entry_p, tp_p, color=up_color, alpha=0.24, zorder=2)
                main_ax.fill_between(x_coords, entry_p, sl_p, color=down_color, alpha=0.22, zorder=2)
                main_ax.hlines(tp_p, box_start, box_end, colors=up_color, linestyles="-", linewidths=1.0, zorder=4)
                main_ax.hlines(entry_p, box_start, box_end, colors=text_muted, linestyles="-", linewidths=0.8, zorder=4)
                main_ax.hlines(sl_p, box_start, box_end, colors=down_color, linestyles="-", linewidths=1.0, zorder=4)

            if visual_variant:
                chosen_variant = visual_variant
            elif is_custom:
                c_variants = theme.get("variants", ["price_range"])
                if not isinstance(c_variants, list) or not c_variants:
                    c_variants = ["price_range"]
                chosen_variant = str(random.choice(c_variants))
            elif is_researcher:
                chosen_variant = random.choice(["impulse_bar", "price_range", "zone_arrow"])
            else:
                chosen_variant = "price_range"

            yellow_p = None
            show_yellow_line = bool(theme.get("show_yellow_line", True)) if is_custom else (is_researcher and chosen_variant in ("impulse_bar", "zone_arrow"))
            if show_yellow_line and (is_researcher or is_custom):
                cand_y = entry_p + (tp_p - entry_p) * 0.78
                if abs(cand_y - tp_p) / y_span >= 0.055 and abs(cand_y - curr_p) / y_span >= 0.055:
                    yellow_p = cand_y
                    main_ax.axhline(yellow_p, color=yellow_line_color, linestyle=(0, (4, 3)), linewidth=1.1, alpha=0.9, zorder=3)

            if chosen_variant == "none":
                pass
            elif chosen_variant == "impulse_bar":
                # Signature AI Researcher thick solid vertical impulse bar beside last candles
                bar_x = n_bars - 0.15
                bar_w = 1.05
                bar_col = down_color if not is_long else up_color
                bar_y0 = min(curr_p, tp_p)
                bar_h = abs(tp_p - curr_p)
                impulse_rect = patches.Rectangle((bar_x, bar_y0), bar_w, bar_h, facecolor=bar_col, edgecolor="none", alpha=0.92, zorder=5)
                main_ax.add_patch(impulse_rect)
            elif chosen_variant == "zone_arrow":
                # Highlighted golden/amber liquidity zone + clean white directional arrow inside TP zone
                zone_h = y_span * 0.055
                zone_center = entry_p
                zone_rect = patches.Rectangle(
                    (max(0, n_bars - 14), zone_center - zone_h / 2.0),
                    21.5, zone_h, facecolor="#f0b90b", alpha=0.14, edgecolor="none", zorder=2,
                )
                main_ax.add_patch(zone_rect)
                arrow_x0 = box_start + 1.2
                arrow_x1 = box_end - 1.5
                white_arrow = patches.FancyArrowPatch(
                    (arrow_x0, entry_p), (arrow_x1, tp_p),
                    arrowstyle="-|>,head_length=7,head_width=4.5",
                    color="#ffffff", linewidth=2.2, zorder=6,
                )
                main_ax.add_patch(white_arrow)
            else:
                # TradingView Price-Range Directional Arrow Box right alongside Position Tool
                m_start = n_bars + 8.5
                m_end = n_bars + 13.5
                m_mid = (m_start + m_end) / 2.0
                m_color = (custom_arrow_color if is_custom else "#2962ff") if is_long else down_color
                m_alpha = 0.16

                m_y0 = min(curr_p, tp_p)
                m_h = abs(tp_p - curr_p)
                m_rect = patches.Rectangle((m_start, m_y0), m_end - m_start, m_h, facecolor=m_color, alpha=m_alpha, edgecolor="none", zorder=2)
                main_ax.add_patch(m_rect)

                main_ax.hlines(tp_p, m_start, m_end, colors=m_color, linestyles="-", linewidths=1.5, zorder=5)
                main_ax.hlines(curr_p, m_start, m_end, colors=m_color, linestyles="-", linewidths=1.5, zorder=5)

                arrow = patches.FancyArrowPatch(
                    (m_mid, curr_p), (m_mid, tp_p),
                    arrowstyle="-|>,head_length=6,head_width=4",
                    color=m_color, linewidth=1.8, zorder=6,
                )
                main_ax.add_patch(arrow)

                # Sleek Floating Move Badge (+X.XX% / -X.XX%) above or below arrow
                move_diff = abs(tp_p - curr_p)
                move_pct = (move_diff / curr_p) * 100 if curr_p else 0.0
                move_sign = "+" if is_long else "-"
                badge_y = tp_p + (p_range * 0.04) if is_long else tp_p - (p_range * 0.04)
                main_ax.text(
                    m_mid, badge_y, f" {move_sign}{fmt_price(move_diff)} ({move_sign}{move_pct:.2f}%) ",
                    color="#ffffff", fontsize=8.5, fontweight="bold",
                    ha="center", va="bottom" if is_long else "top",
                    bbox=dict(boxstyle="round,pad=0.28", fc="#2a2e39", ec="#363c4e", lw=0.8),
                    zorder=9,
                )

            # Dotted current price line across canvas
            price_pill_col = up_color if is_long else down_color
            main_ax.axhline(curr_p, color=price_pill_col, linestyle=":", linewidth=1.0, alpha=0.85, zorder=4)

            # Right Y-Axis Colored Price Pills (SL, Entry if distinct, Yellow Liquidity, TP, Current)
            pill_specs = [
                (sl_p, down_color, "#ffffff", 9),
                (tp_p, up_color, "#ffffff", 9),
                (curr_p, price_pill_col, "#ffffff", 11),
            ]
            if entry_p != curr_p:
                pill_specs.append((entry_p, "#787b86", "#ffffff", 10))
            if yellow_p is not None:
                pill_specs.append((yellow_p, yellow_line_color, "#131722", 10))

            for pv, bg_p, fg_p, z_p in pill_specs:
                pill_positions.append(pv)
                main_ax.text(
                    1.008, pv, f" {fmt_price(pv)} ",
                    transform=main_ax.get_yaxis_transform(),
                    color=fg_p, fontsize=8.8, fontweight="bold", va="center", ha="left",
                    bbox=dict(boxstyle="square,pad=0.30", fc=bg_p, ec="none"),
                    zorder=z_p,
                )
        else:
            main_ax.axhline(curr_p, color=up_color, linestyle=":", linewidth=1.0, alpha=0.85, zorder=4)
            pill_positions.append(curr_p)
            main_ax.text(
                1.008, curr_p, f" {fmt_price(curr_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#ffffff", fontsize=8.8, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="square,pad=0.30", fc=up_color, ec="none"),
                zorder=10,
            )

        # Suppress grey Y-axis tick labels that collide behind colored pills
        hide_ticks = bool(theme.get("hide_overlapping_ticks", True)) if is_custom else True
        if hide_ticks:
            fig.canvas.draw()
            for tick_lbl in main_ax.get_yticklabels():
                ty = tick_lbl.get_position()[1]
                if any(abs(ty - pv) / y_span < 0.055 for pv in pill_positions):
                    tick_lbl.set_visible(False)

        # Far-left subtle '>' sidebar tab + Bottom-left circular TV mark
        show_sidebar_tab = bool(theme.get("show_sidebar_tab", False)) if is_custom else is_researcher
        if show_sidebar_tab:
            tab_patch = patches.FancyBboxPatch(
                (0.0, 0.115), 0.016, 0.045,
                boxstyle="round,pad=0.002,rounding_size=0.008",
                transform=fig.transFigure, facecolor="#eaecef", edgecolor="none", zorder=9,
            )
            fig.patches.append(tab_patch)
            fig.text(0.008, 0.137, ">", color="#131722", fontsize=8.5, fontweight="bold", ha="center", va="center", zorder=10)

        show_tv_badge = bool(theme.get("show_tv_badge", True)) if is_custom else True
        if show_tv_badge:
            tv_circle = patches.Circle((0.068, 0.065), 0.036, transform=main_ax.transAxes, facecolor=grid_color, edgecolor="#2a2e39", linewidth=1.0, zorder=8)
            main_ax.add_patch(tv_circle)
            main_ax.text(0.068, 0.064, "TV", transform=main_ax.transAxes, color=text_color, fontsize=9.5, fontweight="bold", ha="center", va="center", zorder=9)

        # Clean Bottom Timestamps (keep bottom-right corner clear for Binance auto-watermark)
        if n_bars >= 4:
            ts_positions = [
                (0.06, df.index[0]),
                (0.32, df.index[n_bars // 3]),
                (0.58, df.index[(2 * n_bars) // 3]),
                (0.80, df.index[-1]),
            ]
            dt_fmt = "%m-%d %H:%M" if active_tf == "4h" else "%H:%M"
            for xp, dt_val in ts_positions:
                fig.text(xp, 0.040, dt_val.strftime(dt_fmt), color=text_muted, fontsize=9.5, fontweight="bold", ha="center", va="center")

        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        prefix = filename_prefix or setup.coin
        style_slug = "custom" if is_custom else ("ai_researcher" if is_researcher else "cryptonexus")
        output_file = self.output_dir / f"{prefix}_{style_slug}_{active_tf}_{timestamp_str}.png"

        fig.savefig(output_file, dpi=145, facecolor=bg_color, edgecolor="none")
        plt.close(fig)
        logger.info(f"Generated Clean TradingView-Binance 1:1 ({active_tf}) chart: {output_file}")
        return output_file
