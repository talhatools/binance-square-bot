"""Unit tests for AI post writing and character constraints."""
from src.ai_writer import AIWriter
from src.technical_analysis import TechnicalAnalyzer
from tests.test_technical_analysis import _generate_synthetic_candles


def test_template_fallback_and_length():
    writer = AIWriter(api_key=None)  # forces fallback template
    analyzer = TechnicalAnalyzer()

    df_1h = _generate_synthetic_candles(60, "bullish")
    df_4h = _generate_synthetic_candles(60, "bullish")
    setup = analyzer.analyze("BTCUSDT", df_1h, df_4h)

    text = writer.generate_post_text(setup)
    assert "$BTC" in text
    assert "not financial advice" not in text.lower()
    assert "nfa" not in text.lower()
    assert any(term in text.lower() for term in ["trade", "entry", "position", "targets", "print"])
    assert len(text) <= 1200
    assert "Full setup on the chart below." in text

    short_text = writer.generate_post_text(setup, post_style="clean")
    assert len(short_text) <= 600


def test_enforce_length_and_cta():
    writer = AIWriter(api_key=None)
    long_text = "Bullish momentum on $ETH. Not financial advice. " * 30
    cleaned = writer._enforce_length_and_cta(long_text)
    assert "not financial advice" not in cleaned.lower()
    assert len(cleaned) <= 600
    assert any(term in cleaned.lower() for term in ["trade", "position", "entry", "targets"])


def test_clean_disclaimers():
    writer = AIWriter(api_key=None)
    dirty_text = "$SOL setup.\nNot financial advice.\nDYOR!\nThis is not financial advice."
    cleaned = writer._clean_disclaimers(dirty_text)
    assert "financial advice" not in cleaned.lower()
    assert "dyor" not in cleaned.lower()
    assert "$SOL setup." in cleaned


def test_post_style_selection():
    writer = AIWriter(api_key=None)
    analyzer = TechnicalAnalyzer()
    df_1h = _generate_synthetic_candles(60, "bullish")
    df_4h = _generate_synthetic_candles(60, "bullish")
    setup = analyzer.analyze("ETHUSDT", df_1h, df_4h)

    styles = ["cryptonexus", "sniper", "technical", "clean", "conversational", "danger_zone", "whale", "reversal"]
    for style in styles:
        text = writer.generate_post_text(setup, post_style=style)
        assert "$ETH" in text
        assert len(text) > 20
        assert "not financial advice" not in text.lower()
        assert "dyor" not in text.lower()

    # Verify CryptoNexus exact structure on SHORT & LONG
    nexus_text = writer.generate_post_text(setup, post_style="cryptonexus")
    assert "Bias:" in nexus_text
    assert "Plan A:" in nexus_text
    assert "Plan B (invalidation):" in nexus_text
    assert "Where would you place your stop on this trade?" in nexus_text
    assert "Full setup on the chart below." in nexus_text


def test_normalize_post_style_verbose():
    from src.ai_writer import normalize_post_style
    assert normalize_post_style("cryptonexus ➔ SHORT/LONG") == "cryptonexus"
    assert normalize_post_style("cryptonexus_btc") == "cryptonexus"
    assert normalize_post_style("auto (Rotate all styles)") == "auto"
    assert normalize_post_style("sniper - 🚀 Guys, LONG $BTC Now!") == "sniper"
    assert normalize_post_style("technical ➔ BTC structure") == "technical"
    assert normalize_post_style("clean: Clean Setup") == "clean"
    assert normalize_post_style("danger_zone ...") == "danger_zone"
    assert normalize_post_style("whale trap") == "whale"
    assert normalize_post_style("reversal recovery") == "reversal"
    assert normalize_post_style(None) == "cryptonexus"
    assert normalize_post_style("") == "cryptonexus"


