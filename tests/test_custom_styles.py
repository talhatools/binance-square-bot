"""Unit tests for user-defined custom post styles, custom chart themes, and custom chart images."""
import tempfile
from pathlib import Path
from src.ai_writer import AIWriter, normalize_post_style
from src.chart_generator import ChartGenerator, load_custom_chart_theme
from src.technical_analysis import TechnicalAnalyzer
from tests.test_technical_analysis import _generate_synthetic_candles


def test_normalize_custom_post_styles():
    assert normalize_post_style("custom") == "custom"
    assert normalize_post_style("my_style") == "custom"
    assert normalize_post_style("custom:short_vip") == "custom:short_vip"
    assert normalize_post_style("custom:short_vip - description") == "custom:short_vip"


def test_custom_post_style_from_json_and_env(monkeypatch):
    writer = AIWriter(api_key=None)
    analyzer = TechnicalAnalyzer()
    setup = analyzer.analyze(
        "BTCUSDT",
        _generate_synthetic_candles(60, "bullish"),
        _generate_synthetic_candles(60, "bullish"),
    )

    text_default = writer.generate_post_text(setup, post_style="custom")
    assert "$BTC" in text_default
    assert setup.direction in text_default

    text_named = writer.generate_post_text(setup, post_style="custom:short_vip")
    assert "$BTC" in text_named
    assert "ALERT" in text_named
    assert "TP:" in text_named
    assert "SL:" in text_named

    monkeypatch.setenv("CUSTOM_POST_TEMPLATE", "ENV {cashtag} {direction} {unknown_placeholder}")
    text_env = writer.generate_post_text(setup, post_style="custom")
    assert text_env.startswith("ENV $BTC ")
    assert "{unknown_placeholder}" in text_env


def test_custom_chart_theme_and_image(monkeypatch):
    theme = load_custom_chart_theme("gold_dark")
    assert theme.get("aspect") == "16:9"

    analyzer = TechnicalAnalyzer()
    setup = analyzer.analyze(
        "ETHUSDT",
        _generate_synthetic_candles(60, "bullish"),
        _generate_synthetic_candles(60, "bullish"),
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        gen = ChartGenerator(output_dir=tmp_dir, default_style="custom")
        path_default = gen.generate_chart(setup, style="custom", timeframe="1h")
        assert Path(path_default).exists()
        assert "custom_1h" in Path(path_default).name
        assert Path(path_default).stat().st_size > 1000

        path_gold = gen.generate_chart(setup, style="custom:gold_dark", timeframe="4h")
        assert Path(path_gold).exists()
        assert "custom_4h" in Path(path_gold).name
        assert Path(path_gold).stat().st_size > 1000

        # Direct static custom image override
        dummy_img = Path(tmp_dir) / "my_brand_chart.png"
        dummy_img.write_bytes(b"\x89PNG\r\n\x1a\nfakeimagebytes")
        monkeypatch.setenv("CUSTOM_CHART_IMAGE", str(dummy_img))
        resolved = gen.generate_chart(setup, style="custom_image")
        assert Path(resolved) == dummy_img
