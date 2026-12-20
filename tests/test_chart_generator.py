"""Unit tests for Candlestick Chart generation (Dual Style: TradingView & Binance App)."""
import tempfile
from pathlib import Path
from src.chart_generator import ChartGenerator
from src.technical_analysis import TechnicalAnalyzer
from tests.test_technical_analysis import _generate_synthetic_candles


def test_chart_generation_both_styles():
    with tempfile.TemporaryDirectory() as tmp_dir:
        chart_gen = ChartGenerator(output_dir=tmp_dir, watermark_text="Talha Sniper", default_style="both")
        analyzer = TechnicalAnalyzer()

        df_1h = _generate_synthetic_candles(60, "bullish")
        df_4h = _generate_synthetic_candles(60, "bullish")
        setup = analyzer.analyze("SOLUSDT", df_1h, df_4h)

        # 1. Test TradingView style
        tv_path = chart_gen.generate_chart(setup, bars_count=40, style="tradingview")
        assert Path(tv_path).exists()
        assert Path(tv_path).stat().st_size > 1000

        # 2. Test Binance App competitor style
        binance_path = chart_gen.generate_chart(setup, bars_count=40, style="competitor")
        assert Path(binance_path).exists()
        assert Path(binance_path).stat().st_size > 1000

        # 3. Test Binance App Sada (clean, no lines, no logo) style
        sada_path = chart_gen.generate_chart(setup, bars_count=40, style="sada")
        assert Path(sada_path).exists()
        assert "sada" in Path(sada_path).name
        assert Path(sada_path).stat().st_size > 1000

        # 4. Test Binance Mobile App Portrait Screenshot style
        mobile_path = chart_gen.generate_chart(setup, bars_count=35, style="mobile")
        assert Path(mobile_path).exists()
        assert "mobile" in Path(mobile_path).name
        assert Path(mobile_path).stat().st_size > 1000

        # 5. Test TradingView 4H style
        tv_4h_path = chart_gen.generate_chart(setup, bars_count=40, style="tradingview", timeframe="4h")
        assert Path(tv_4h_path).exists()
        assert "4h" in Path(tv_4h_path).name.lower()
        assert Path(tv_4h_path).stat().st_size > 1000

        # 6. Test CryptoNexus & AI Researcher 1:1 TradingView-in-Binance styles
        nexus_path = chart_gen.generate_chart(setup, bars_count=40, style="cryptonexus", timeframe="4h")
        assert Path(nexus_path).exists()
        assert "cryptonexus_4h" in Path(nexus_path).name.lower()
        assert Path(nexus_path).stat().st_size > 1000

        researcher_path = chart_gen.generate_chart(setup, bars_count=38, style="ai_researcher", timeframe="1h")
        assert Path(researcher_path).exists()
        assert "ai_researcher_1h" in Path(researcher_path).name.lower()
        assert Path(researcher_path).stat().st_size > 1000

        auto_path = chart_gen.generate_chart(setup, bars_count=40, style="cryptonexus", timeframe="auto")
        assert Path(auto_path).exists()
        assert any(tf in Path(auto_path).name.lower() for tf in ("cryptonexus_1h", "cryptonexus_4h"))
        assert Path(auto_path).stat().st_size > 1000

        # 7. Test alternating default style
        alt_path = chart_gen.generate_chart(setup, bars_count=40)
        assert Path(alt_path).exists()
        assert Path(alt_path).stat().st_size > 1000
