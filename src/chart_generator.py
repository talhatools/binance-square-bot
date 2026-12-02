"""Chart Generator: Creates authentic TradingView Pro and Binance App competitor-style charts."""
import os
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import itertools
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


def draw_binance_watermark(ax):
    """Draws official subtle Binance diamond logo and text in center of chart."""
    cx, cy = 0.44, 0.50
    # Central diamond
    d_center = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.045, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)
    # Inner hole
    d_hole = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.022, orientation=0, transform=ax.transAxes, facecolor="#202630", alpha=1.0)
    # Middle diamond inside hole
    d_mid = patches.RegularPolygon((cx, cy), numVertices=4, radius=0.010, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)
    
    # 4 satellite diamond points (top, bottom, left, right)
    d_top = patches.RegularPolygon((cx, cy + 0.055), numVertices=4, radius=0.012, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)
    d_bot = patches.RegularPolygon((cx, cy - 0.055), numVertices=4, radius=0.012, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)
    d_left = patches.RegularPolygon((cx - 0.055, cy), numVertices=4, radius=0.012, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)
    d_right = patches.RegularPolygon((cx + 0.055, cy), numVertices=4, radius=0.012, orientation=0, transform=ax.transAxes, facecolor="#ffffff", alpha=0.035)

    ax.add_patch(d_center)
    ax.add_patch(d_hole)
    ax.add_patch(d_mid)
    ax.add_patch(d_top)
    ax.add_patch(d_bot)
    ax.add_patch(d_left)
    ax.add_patch(d_right)

    # BINANCE Text
    ax.text(
        cx + 0.12, cy, "BINANCE",
        transform=ax.transAxes,
        fontsize=24, fontweight="bold", color="#ffffff",
        alpha=0.035, ha="left", va="center",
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
        default_timeframe: str = "4h",
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.watermark_text = watermark_text
        self.default_style = default_style.lower()
        self.default_timeframe = default_timeframe.lower()
        self._style_cycle = itertools.cycle(["cryptonexus", "tradingview", "sada", "mobile", "competitor"])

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
        - 'cryptonexus' / 'binance_pro' (Default: Binance Futures dark with EMA34/89 ribbon, EMA200, RSI 6/12/24, trendlines, R:R box, 4H)
        - 'tradingview' (TradingView Pro dark style with RSI sub-panel, 4H)
        - 'sada' / 'clean' (Pure landscape Binance screenshot - NO lines, NO logo)
        - 'mobile' / 'binance_mobile' (Authentic Binance Mobile App portrait screenshot)
        - 'competitor' / 'binance' (Competitor landscape with trendlines, TP/SL levels, and watermark)
        - 'both' / 'alternate' (Alternates automatically on each post)
        """
        chosen_style = (style or self.default_style).lower()
        chosen_tf = (timeframe or getattr(self, "default_timeframe", "4h")).lower()

        if chosen_style in ("both", "alternate", "auto", "mix"):
            chosen_style = next(self._style_cycle)

        if chosen_style in ("cryptonexus", "binance_pro", "vegas", "nexus", "binance_rsi"):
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
        Renders the Hybrid Pro 4H Chart (Binance Futures Pro + TradingView Position Tool):
        - 4H timeframe active by default (72 candles filling ~90% of canvas width)
        - EMA34/EMA89 shaded Vegas ribbon + EMA200 + MA7/MA25/MA99 legend
        - Clean Support & Resistance dashed levels
        - TradingView-style Risk/Reward Position Tool anchored at latest candles
          with colored Target / Price / Stop rounded axis pills
        - Multi-RSI sub-panel (RSI 6 / 12 / 24) with 30-70 shaded zone
        - Volume sub-panel with MA(5) / MA(10)
        - Right indicator selector sidebar (MA, EMA, BOLL, SAR, AVL, SUPER, VOL)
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

        bg_color = "#181c24"
        up_color = "#089981"
        down_color = "#f23645"
        text_color = "#eaecef"
        text_muted = "#848e9c"
        grid_color = "#242934"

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
            mpf.make_addplot(ema200, color="#f0b90b", width=1.2, panel=0),
            mpf.make_addplot(rsi6, color="#f0b90b", width=1.05, panel=1),
            mpf.make_addplot(rsi12, color="#e040fb", width=1.05, panel=1),
            mpf.make_addplot(rsi24, color="#7e57c2", width=1.05, panel=1),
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
        if setup.direction in ("LONG", "SHORT"):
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
        y_max = max_p + (p_range * 0.16)

        fig, axlist = mpf.plot(
            df,
            type="candle",
            style=custom_style,
            volume=False,
            addplot=add_plots,
            ylim=(y_min, y_max),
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

        # Tight stacked geometry with zero wasted blank margins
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
        extra_bars = 8
        main_ax.set_xlim(-0.5, n_bars + extra_bars)
        rsi_ax.set_xlim(-0.5, n_bars + extra_bars)
        vol_ax.set_xlim(-0.5, n_bars + extra_bars)

        # Price & Volume formatters
        main_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_price(x, use_comma=False)))
        vol_ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: fmt_compact_vol(x, use_comma=False)))

        # Multi-RSI axis formatting (30 / 70 TradingView subtle zone)
        rsi_ax.set_ylim(5, 102)
        rsi_ax.set_yticks([30, 70])
        rsi_ax.axhline(70, color="#f23645", linestyle="--", linewidth=0.8, alpha=0.45)
        rsi_ax.axhline(50, color="#787b86", linestyle=":", linewidth=0.7, alpha=0.35)
        rsi_ax.axhline(30, color="#089981", linestyle="--", linewidth=0.8, alpha=0.45)
        rsi_ax.axhspan(30, 70, color="#9353d3", alpha=0.06, zorder=0)

        # Clean bottom date timeline (leaving bottom-right corner clear for Binance's watermark)
        plt.setp(main_ax.get_xticklabels(), visible=False)
        plt.setp(rsi_ax.get_xticklabels(), visible=False)
        plt.setp(vol_ax.get_xticklabels(), visible=False)

        timeline_top = lines.Line2D([chart_left, chart_left + chart_width], [0.050, 0.050], transform=fig.transFigure, color=grid_color, linewidth=0.9)
        fig.lines.append(timeline_top)
        if n_bars >= 2:
            first_dt = df.index[0].strftime("%m-%d %H:%M")
            mid_dt = df.index[n_bars // 2].strftime("%m-%d %H:%M")
            last_dt = df.index[-1].strftime("%m-%d %H:%M")
            fig.text(0.16, 0.026, first_dt, color=text_muted, fontsize=8.0, ha="center", va="center")
            fig.text(0.46, 0.026, mid_dt, color=text_muted, fontsize=8.0, ha="center", va="center")
            fig.text(0.76, 0.026, last_dt, color=text_muted, fontsize=8.0, ha="center", va="center")

        # Shaded EMA34-EMA89 Vegas Ribbon Band
        x_idx = np.arange(n_bars)
        main_ax.fill_between(x_idx, ema34.values, ema89.values, color="#29b6f6", alpha=0.16, zorder=1)

        # Subtle TradingView-style centered watermark (COINUSDT · 4H + BRAND)
        base_sym = setup.coin.replace("USDT", "")
        main_ax.text(
            0.46, 0.54, f"{base_sym}USDT · {active_tf.upper()}",
            transform=main_ax.transAxes,
            fontsize=38, fontweight="bold",
            color="#ffffff", alpha=0.036,
            ha="center", va="center", zorder=0,
        )
        if self.watermark_text:
            main_ax.text(
                0.46, 0.39, f"{self.watermark_text.upper()}",
                transform=main_ax.transAxes,
                fontsize=22, fontweight="bold",
                color="#ffffff", alpha=0.044,
                ha="center", va="center", zorder=0,
            )

        # 2-Line MA & EMA Legend inside top-left of main panel
        l_ma7 = ma7.iloc[-1] if not np.isnan(ma7.iloc[-1]) else curr_p
        l_ma25 = ma25.iloc[-1] if not np.isnan(ma25.iloc[-1]) else curr_p
        l_ma99 = ma99.iloc[-1] if not np.isnan(ma99.iloc[-1]) else curr_p
        l_ema34 = ema34.iloc[-1] if not np.isnan(ema34.iloc[-1]) else curr_p
        l_ema89 = ema89.iloc[-1] if not np.isnan(ema89.iloc[-1]) else curr_p
        l_ema200 = ema200.iloc[-1] if not np.isnan(ema200.iloc[-1]) else curr_p

        main_ax.text(0.010, 0.978, f"MA(7): {fmt_price(l_ma7)}", transform=main_ax.transAxes, color="#f0b90b", fontsize=7.5, fontweight="bold", va="top", zorder=11)
        main_ax.text(0.145, 0.978, f"MA(25): {fmt_price(l_ma25)}", transform=main_ax.transAxes, color="#e040fb", fontsize=7.5, fontweight="bold", va="top", zorder=11)
        main_ax.text(0.285, 0.978, f"MA(99): {fmt_price(l_ma99)}", transform=main_ax.transAxes, color="#9c27b0", fontsize=7.5, fontweight="bold", va="top", zorder=11)

        main_ax.text(0.010, 0.930, f"EMA34: {fmt_price(l_ema34)}", transform=main_ax.transAxes, color="#2196f3", fontsize=7.5, fontweight="bold", va="top", zorder=11)
        main_ax.text(0.145, 0.930, f"EMA89: {fmt_price(l_ema89)}", transform=main_ax.transAxes, color="#e91e63", fontsize=7.5, fontweight="bold", va="top", zorder=11)
        main_ax.text(0.285, 0.930, f"EMA200: {fmt_price(l_ema200)}", transform=main_ax.transAxes, color="#ff9800", fontsize=7.5, fontweight="bold", va="top", zorder=11)

        # Clean Support & Resistance Levels (from TradingView style)
        if setup.support_level > 0:
            main_ax.axhline(setup.support_level, color="#089981", linestyle="--", linewidth=0.95, alpha=0.50)
            main_ax.text(
                0.010, setup.support_level, f"Support {fmt_price(setup.support_level)}",
                transform=main_ax.get_yaxis_transform(),
                color="#089981", fontsize=7.5, va="bottom",
            )
        if setup.resistance_level > 0:
            main_ax.axhline(setup.resistance_level, color="#f23645", linestyle="--", linewidth=0.95, alpha=0.50)
            main_ax.text(
                0.010, setup.resistance_level, f"Resistance {fmt_price(setup.resistance_level)}",
                transform=main_ax.get_yaxis_transform(),
                color="#f23645", fontsize=7.5, va="bottom",
            )

        # High & Low Swing Price Ticks (skip if inside Position Tool overlap zone)
        high_idx = int(df["High"].values.argmax())
        high_val = float(df["High"].iloc[high_idx])
        low_idx = int(df["Low"].values.argmin())
        low_val = float(df["Low"].iloc[low_idx])

        if not (setup.direction in ("LONG", "SHORT") and high_idx >= n_bars - 7):
            main_ax.text(high_idx, high_val, f" {fmt_price(high_val)}", color=text_color, fontsize=7.8, fontweight="bold", va="bottom", ha="center")
        if not (setup.direction in ("LONG", "SHORT") and low_idx >= n_bars - 7):
            main_ax.text(low_idx, low_val, f" {fmt_price(low_val)}", color=text_color, fontsize=7.8, fontweight="bold", va="top", ha="center")

        # Official TradingView Position Tool anchored at the latest candles!
        if setup.direction in ("LONG", "SHORT"):
            box_start = max(0, n_bars - 5)
            box_end = n_bars + 6.5
            x_coords = np.array([box_start, box_end])

            tp_p = setup.target_price
            sl_p = setup.stop_loss

            if setup.direction == "LONG":
                tp_pct = ((tp_p - curr_p) / curr_p) * 100 if curr_p else 0
                sl_pct = ((curr_p - sl_p) / curr_p) * 100 if curr_p else 0
            else:
                tp_pct = ((curr_p - tp_p) / curr_p) * 100 if curr_p else 0
                sl_pct = ((sl_p - curr_p) / curr_p) * 100 if curr_p else 0

            main_ax.fill_between(x_coords, curr_p, tp_p, color="#089981", alpha=0.22, zorder=2)
            main_ax.fill_between(x_coords, curr_p, sl_p, color="#f23645", alpha=0.20, zorder=2)

            main_ax.hlines(tp_p, box_start, box_end, colors="#089981", linestyles="-", linewidths=1.5, zorder=4)
            main_ax.hlines(curr_p, box_start, box_end, colors="#ffffff", linestyles="--", linewidths=1.1, zorder=4)
            main_ax.hlines(sl_p, box_start, box_end, colors="#f23645", linestyles="-", linewidths=1.5, zorder=4)

            # Circular anchor point on entry bar
            main_ax.scatter([box_start], [curr_p], color="#ffffff", s=32, zorder=8, edgecolors=bg_color, linewidths=1.0)

            mid_x = (box_start + box_end) / 2
            main_ax.text(
                mid_x, curr_p, f"  Risk/Reward: {setup.risk_reward:.1f}  ",
                color="#ffffff", fontsize=7.5, fontweight="bold", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.22", fc="#1e222d", ec="#363c4e", lw=0.9),
                zorder=7,
            )

            tp_sign = "+" if setup.direction == "LONG" else "-"
            sl_sign = "-" if setup.direction == "LONG" else "+"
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

            # Right Y-axis colored rounded pills (TP green, Current white, SL red)
            main_ax.text(
                1.002, tp_p, f" {fmt_price(tp_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#ffffff", fontsize=8.0, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="round,pad=0.22", fc="#089981", ec="none"),
                zorder=9,
            )
            main_ax.text(
                1.002, sl_p, f" {fmt_price(sl_p)} ",
                transform=main_ax.get_yaxis_transform(),
                color="#ffffff", fontsize=8.0, fontweight="bold", va="center", ha="left",
                bbox=dict(boxstyle="round,pad=0.22", fc="#f23645", ec="none"),
                zorder=9,
            )

        # Dashed white current price line + crisp white price pill
        main_ax.axhline(curr_p, color="#9ba3b0", linestyle="--", linewidth=0.85, alpha=0.75, zorder=4)
        main_ax.text(
            1.002, curr_p, f" {fmt_price(curr_p)} ",
            transform=main_ax.get_yaxis_transform(),
            color="#131722", fontsize=8.0, fontweight="bold", va="center", ha="left",
            bbox=dict(boxstyle="round,pad=0.22", fc="#eaecef", ec="none"),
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

        # Top Binance Futures Header + TradingView Setup Badge
        last_row = df.iloc[-1]
        prev_close = df.iloc[-2]["Close"] if len(df) > 1 else last_row["Close"]
        chg = ((last_row["Close"] - prev_close) / prev_close) * 100 if prev_close else 0
        price_color = up_color if chg >= 0 else down_color
        chg_sign = "+" if chg >= 0 else ""

        for dy in (-0.005, 0.0, 0.005):
            m_line = lines.Line2D([0.015, 0.027], [0.948 + dy, 0.948 + dy], transform=fig.transFigure, color=text_color, linewidth=1.6)
            fig.lines.append(m_line)

        fig.text(0.036, 0.944, f"{base_sym}USDT", fontsize=13, color="#ffffff", fontweight="bold")
        fig.text(0.125, 0.946, " Perp ", fontsize=7.5, color=text_muted, fontweight="bold", bbox=dict(boxstyle="round,pad=0.2", fc="#2b313a", ec="none"))
        fig.text(0.175, 0.945, fmt_price(curr_p), fontsize=13.5, color=price_color, fontweight="bold")
        fig.text(0.175, 0.916, f"${fmt_price(curr_p)}  {chg_sign}{chg:.2f}%", fontsize=8.5, color=price_color, fontweight="bold")

        h_24h = float(df["High"].max())
        l_24h = float(df["Low"].min())
        tot_vol = float(df["Volume"].sum())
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

        # Setup Direction Pill & Brand Badge cleanly placed at top right
        if setup.direction in ("LONG", "SHORT"):
            dir_color = up_color if setup.direction == "LONG" else down_color
            fig.text(
                0.760, 0.935, f"● {setup.direction} SETUP",
                fontsize=9.0, fontweight="bold", color=dir_color,
                bbox=dict(boxstyle="round,pad=0.25", fc=f"{dir_color}22", ec=dir_color, lw=0.8),
            )
        if self.watermark_text:
            fig.text(
                0.985, 0.935, f"{self.watermark_text.upper()}",
                fontsize=9.0, fontweight="bold", color="#f0b90b", ha="right",
                bbox=dict(boxstyle="round,pad=0.28", fc="#1e222d", ec="#f0b90b50", lw=0.9),
            )

        # Timeframe Bar (4h highlighted active!)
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
        logger.info(f"Generated Hybrid Pro EMA/RSI 4H chart ({active_tf}): {output_file}")
        return output_file
