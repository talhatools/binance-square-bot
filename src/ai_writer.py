"""AI Writer: Uses Anthropic Claude API (or diverse competitor-style templates) to generate punchy, varied Binance Square posts."""
import os
import json
import random
import time
import logging
import re
from pathlib import Path
from typing import Optional, Dict, Any, List
from anthropic import Anthropic, APIError, RateLimitError
from src.technical_analysis import TradeSetup

logger = logging.getLogger(__name__)

CALL_TO_ACTIONS = [
    "👉 Take this trade now & let's print together! 🚀",
    "⚡ Open your position below & ride the momentum! 💰",
    "🔥 High probability setup! Enter now & hit the targets! 🎯",
    "🚀 Don't miss this entry! Trade now & secure profits! 💎",
    "👇 Perfect entry zone confirmed! Tap below to trade now! 📈",
    "👉 Execute trade on this coin now! 💰",
]

COMPETITOR_ARCHETYPES = [
    {
        "name": "ultra_short_sniper",
        "description": "Ultra-Short & Punchy Sniper Alert (under 250 characters)",
        "prompt_instruction": """
Format: Ultra-Short, urgent sniper trade call (strictly under 250 characters).
Structure:
- Attention hook: '🚀 Guys, {action} {cashtag} Now!'
- Clear levels:
  📍 Entry Current Price: {entry}
  🎯 TP1: {tp1}
  🎯 TP2: {tp2}
  🛑 Stop Loss: {sl}
- Closing: '👉 Execute trade on {cashtag} now! 💰'
Keep it ultra-concise and laser-focused for quick mobile traders.
""",
    },
    {
        "name": "exhaustion_danger_zone",
        "description": "Danger Zone & Liquidity Trap Breakdown (400-520 characters)",
        "prompt_instruction": """
Format: Market Structure & Liquidity Trap Breakdown (400-520 characters).
Structure:
- Strong hook: '{cashtag} IS ENTERING THE CRITICAL DANGER ZONE ... WATCHING FOR THE UNWIND'
- Stance: 'I’m looking for a BIG {direction} on {cashtag} around this area.'
- Levels: Entry Zone, TP1, TP2, Final Target (TP3), and Stop Loss.
- Rationale: Explain that after a vertical move, price is stretched at key level ({key_level}), RSI ({rsi_1h:.1f}) shows exhaustion, and liquidity is sitting on the other side.
- Closing: 'Trade on {cashtag} here 👇'
""",
    },
    {
        "name": "technical_multi_tp",
        "description": "Technical Multi-Timeframe Breakdown with Percentage Targets (450-550 characters)",
        "prompt_instruction": """
Format: Disciplined Multi-Timeframe Technical Breakdown with Percentage Targets (450-550 characters).
Structure:
- 1H/4H trend summary: '{base_asset} is reacting at key structure on the 1H/4H chart.'
- Bias: '🔴 {direction} {cashtag} /USDT (Bias: {bias}, R:R {risk_reward:.1f})'
- Levels with estimated % moves: Entry Zone, TP1, TP2, TP3, SL.
- Technical bullet points: Price vs MA20 ({ma20_1h:.4f}) and 1H RSI ({rsi_1h:.1f}).
- Action plan: Take partial profit at TP1, then trail SL to breakeven.
- Closing: '👇 Tap below to execute trade on {cashtag}!'
""",
    },
    {
        "name": "conversational_community_hook",
        "description": "Conversational Community Story Hook & Question (380-480 characters)",
        "prompt_instruction": """
Format: Conversational Community Story Hook (380-480 characters).
Structure:
- Question hook: 'guys, have you seen what’s happening with {cashtag} ? 🚨'
- Observation: Relatable summary of the sharp price move and why momentum is stalling/turning.
- Trade setup: Entry Zone, Stop Loss, and Targets (TP1 ➔ TP2 ➔ TP3).
- Community question + action CTA: 'Are the {opponents} running out of fuel or will they surprise us? 👇 Trade {cashtag} below! 🔥'
""",
    },
    {
        "name": "clean_trading_idea",
        "description": "Clean High-Impact Trading Idea with Widget CTA (240-340 characters)",
        "prompt_instruction": """
Format: Clean High-Impact Trading Idea (240-340 characters).
Structure:
- Headline: '{cashtag} BIG {direction} : [Reason why key reaction triggers next explosive move]'
- Setup:
  Trading Setup {direction} {cashtag}:
  📍 Entry: {entry_low} - {entry_high}
  🛑 SL: {sl}
  🎯 TP1: {tp1}
  🎯 TP2: {tp2}
  🎯 TP3: {tp3}
- Direct trade link/widget CTA: 'Trade {cashtag} here :👇'
""",
    },
    {
        "name": "whale_trap_thesis",
        "description": "Whale Order Book Trap Conviction (280-380 characters)",
        "prompt_instruction": """
Format: Whale / Big Player Manipulation Thesis (280-380 characters).
Structure:
- Opening: '{cashtag} The harder they push into key levels, the harder the reversal! That’s how big players trap late retail before the real trend expansion.'
- Setup: Entry Zone, TP Target, Stop Loss with R:R.
- Conviction CTA: 'Don't fight the smart money. Just go {direction_lower} on {cashtag} and lock in gains! ⚡'
""",
    },
    {
        "name": "big_reversal_recovery",
        "description": "Big Reversal / Bounce Conviction Setup (350-460 characters)",
        "prompt_instruction": """
Format: Contrarian / Reversal Conviction Setup (350-460 characters).
Structure:
- High conviction opening: 'I’m going to open a BIG {direction} on {cashtag} here.'
- Levels: Entry Zone, Target, Stop Loss.
- Market thesis: 'Look at the chart after that heavy move: {cashtag} is finally holding structure instead of breaking down. The flush already happened—now let's catch the recovery wave with 1:{risk_reward:.1f} R:R.'
- Closing: 'Trade {cashtag} now! 🚀'
""",
    },
    {
        "name": "cryptonexus_signal_plan",
        "description": "CryptoNexus Structured Signal + Why + Plan A / Plan B (700-950 characters)",
        "prompt_instruction": """
Format: Structured CryptoNexus Signal Plan (no emojis).
Structure:
- Opening line: '{base_asset} is losing its short-term trend while the daily picture stays mixed.' (for SHORT) or '{base_asset} is building short-term momentum while the daily picture stays mixed.' (for LONG)
- '{action} {cashtag} /USDT: expecting price to go\\n\\n{up_or_down}'
- 'Bias: {action}. Leaning'
- Entry, TP1 (%), TP2 (%), TP3 (%), SL (%) in plain numbers without $
- 'Plan: enter only inside the zone, take half at TP1, then move the stop to entry.'
- 'Note: moderate conviction only, keep size light.'
- 'Why {action}? X/12 signals agree, 0 against.' followed by 4h trend (EMA50/200), 1h trend (EMA50/200), and 4h RSI momentum.
- 'Plan A:' (breakout trigger toward TP1)
- 'Plan B (invalidation):' (invalidation level at entry high/low)
- 'Where would you place your stop on this trade?'
- 'Full setup on the chart below.'
""",
    },
    {
        "name": "ai_researcher_liquidity",
        "description": "AI Researcher Style: Conversational First-Person Liquidity & Trap Setup with TP/SL + Chart Pointer",
        "prompt_instruction": """
Format: Natural, human first-person liquidity setup modeled on top Binance Square creators (500-950 chars).
Structure:
- Varied conversational hook with {cashtag} and 👀 or 😨.
- Clean 2-line setup:
  TP: {tp3}
  SL: {sl} 👇🏻
- 3 short natural paragraphs discussing liquidity hunts, trapped retail/stops near {key_level}, momentum exhaustion, and defined risk.
- Natural human closing line (no spammy emojis or 'execute trade now').
""",
    },
]


POST_STYLE_ARCHETYPE_MAP = {
    "cryptonexus": "cryptonexus_signal_plan",
    "ai_researcher": "ai_researcher_liquidity",
    "sniper": "ultra_short_sniper",
    "danger_zone": "exhaustion_danger_zone",
    "technical": "technical_multi_tp",
    "conversational": "conversational_community_hook",
    "clean": "clean_trading_idea",
    "whale": "whale_trap_thesis",
    "reversal": "big_reversal_recovery",
}


CUSTOM_POST_STYLES_PATH = Path(__file__).resolve().parent.parent / "custom_styles" / "post_styles.json"


class _SafeFormatDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def load_custom_post_templates(style_name: str = "default", custom_path: Optional[Path] = None) -> List[str]:
    """
    Loads user-defined custom post template(s) from CUSTOM_POST_TEMPLATE env var
    or custom_styles/post_styles.json. Supports either a single string or a list of strings.
    """
    env_template = os.getenv("CUSTOM_POST_TEMPLATE", "").strip()
    if env_template and style_name == "default":
        return [env_template]

    path = Path(custom_path) if custom_path else CUSTOM_POST_STYLES_PATH
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return []
        raw_entry = data.get(style_name)
        if raw_entry is None and style_name != "default":
            raw_entry = data.get("default")
        if isinstance(raw_entry, str) and raw_entry.strip():
            return [raw_entry.strip()]
        if isinstance(raw_entry, list):
            return [str(x).strip() for x in raw_entry if str(x).strip()]
    except Exception as exc:
        logger.warning(f"Failed to load custom post templates from {path}: {exc}")
    return []


def normalize_post_style(style_str: Optional[str]) -> str:
    """Normalizes user/config post style input to canonical archetype key (supports 'custom' and 'custom:<name>')."""
    if not style_str:
        return "cryptonexus"
    raw = str(style_str).strip().lower()
    if raw.startswith("custom:"):
        named = raw.split(":", 1)[1].strip().split()[0]
        return f"custom:{named}" if named else "custom"
    # Extract first token if user passed verbose string (e.g. "auto (Rotate all styles)" or "sniper - 🚀 Guys...")
    first_token = re.split(r"[\s\-_:(]+", raw)[0] if raw else "cryptonexus"

    for candidate in (first_token, raw):
        s = candidate.replace("-", "_").replace(" ", "_")
        if s in ("custom", "my_style", "user", "custom_style"):
            return "custom"
        if s in ("ai_researcher", "researcher", "aicrypto", "ai_crypto", "liquidity"):
            return "ai_researcher"
        if s in ("cryptonexus", "nexus", "creator", "signal_plan", "cryptonexus_signal_plan", "cryptonexus_btc"):
            return "cryptonexus"
        if s in ("sniper", "short", "ultra_short", "fast", "ultra_short_sniper"):
            return "sniper"
        if s in ("danger_zone", "danger", "trap", "breakdown", "exhaustion", "exhaustion_danger_zone"):
            return "danger_zone"
        if s in ("technical", "tech", "multi_tp", "indicator", "technical_multi_tp"):
            return "technical"
        if s in ("conversational", "community", "question", "story", "conversational_community_hook"):
            return "conversational"
        if s in ("clean", "idea", "trading_idea", "simple", "clean_trading_idea"):
            return "clean"
        if s in ("whale", "smart_money", "order_book", "whale_trap_thesis"):
            return "whale"
        if s in ("reversal", "bounce", "recovery", "contrarian", "big_reversal_recovery"):
            return "reversal"
        if s in ("auto", "random", "default"):
            return "auto"

    return "cryptonexus"


def get_sample_posts(coin: str = "BTC") -> Dict[str, str]:
    """Generates preview sample posts for each available style using a model setup."""
    import pandas as pd
    clean_coin = coin.replace("$", "").replace("/", "").replace("-", "").strip().upper()
    if not clean_coin.endswith("USDT"):
        clean_coin = clean_coin + "USDT"

    dummy_setup = TradeSetup(
        coin=clean_coin,
        direction="LONG",
        current_price=91500.0 if "BTC" in clean_coin else 2850.0,
        entry_low=91200.0 if "BTC" in clean_coin else 2830.0,
        entry_high=91800.0 if "BTC" in clean_coin else 2870.0,
        target_price=95000.0 if "BTC" in clean_coin else 3050.0,
        stop_loss=89800.0 if "BTC" in clean_coin else 2760.0,
        risk_reward=2.8,
        support_level=90500.0 if "BTC" in clean_coin else 2800.0,
        resistance_level=95500.0 if "BTC" in clean_coin else 3100.0,
        rsi_1h=56.4,
        ma20_1h=91150.0 if "BTC" in clean_coin else 2840.0,
        ma50_1h=90800.0 if "BTC" in clean_coin else 2810.0,
        ma50_4h=89500.0 if "BTC" in clean_coin else 2750.0,
        timeframe="4h",
        reasons=["Clean 1H MA20 bounce", "Bullish RSI continuation above 50"],
        df_1h=pd.DataFrame(),
        df_4h=pd.DataFrame(),
    )
    writer = AIWriter(disable_api=True)
    return {
        style: writer.generate_post_text(dummy_setup, post_style=style)
        for style in ["cryptonexus", "ai_researcher", "custom", "clean", "sniper", "technical", "conversational", "danger_zone", "whale", "reversal"]
    }


def format_usd_price(val: float) -> str:
    """Formats price always prefixed with '$' like Binance Square human creators ($0.2680, $55.45, $1,485.58)."""
    s = format_price(val)
    return s if s.startswith("$") else f"${s}"


def format_price(val: float) -> str:
    """Formats numeric crypto prices dynamically based on magnitude."""
    if val >= 1000:
        return f"${val:,.1f}" if val % 1 != 0 else f"${int(val):,}"
    elif val >= 100:
        return f"${val:.2f}"
    elif val >= 1:
        return f"{val:.4f}".rstrip("0").rstrip(".") if len(f"{val:.4f}") > 7 else f"{val:.4f}"
    elif val >= 0.01:
        return f"{val:.5f}"
    else:
        return f"{val:.6f}"


def format_plain_price(val: float) -> str:
    """Formats clean decimal price without currency symbol or commas (CryptoNexus format)."""
    if val >= 1000:
        return f"{val:.2f}"
    elif val >= 100:
        return f"{val:.3f}"
    elif val >= 1:
        return f"{val:.4f}"
    elif val >= 0.01:
        return f"{val:.5f}"
    else:
        return f"{val:.6f}"


class AIWriter:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-3-5-sonnet-20241022",
        max_retries: int = 3,
        retry_delay_base: float = 2.0,
        disable_api: bool = False,
        default_post_style: str = "cryptonexus",
    ):
        self.api_key = api_key
        self.model = model
        self.max_retries = max_retries
        self.retry_delay_base = retry_delay_base
        self.disable_api = disable_api
        self.default_post_style = default_post_style
        self.client = Anthropic(api_key=api_key) if (api_key and not disable_api) else None

    def _calculate_laddered_targets(self, setup: TradeSetup) -> Dict[str, float]:
        """Calculates multi-target levels (TP1, TP2, TP3) and percentage changes."""
        curr = setup.current_price
        target = setup.target_price
        sl = setup.stop_loss
        is_long = setup.direction == "LONG"

        if is_long:
            diff = max(target - curr, curr * 0.015)
            tp1 = curr + diff * 0.40
            tp2 = curr + diff * 0.75
            tp3 = target
            pct_tp1 = ((tp1 - curr) / curr) * 100
            pct_tp2 = ((tp2 - curr) / curr) * 100
            pct_tp3 = ((tp3 - curr) / curr) * 100
            pct_sl = ((curr - sl) / curr) * 100
        else:
            diff = max(curr - target, curr * 0.015)
            tp1 = curr - diff * 0.40
            tp2 = curr - diff * 0.75
            tp3 = target
            pct_tp1 = ((curr - tp1) / curr) * 100
            pct_tp2 = ((curr - tp2) / curr) * 100
            pct_tp3 = ((curr - tp3) / curr) * 100
            pct_sl = ((sl - curr) / curr) * 100

        return {
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "pct_tp1": abs(pct_tp1),
            "pct_tp2": abs(pct_tp2),
            "pct_tp3": abs(pct_tp3),
            "pct_sl": abs(pct_sl),
        }

    def _analyze_nexus_signals(self, setup: TradeSetup) -> Dict[str, Any]:
        """Computes 4H/1H EMA50, EMA200, and 4H RSI metrics for the CryptoNexus signal plan."""
        from src.market_scanner import compute_rsi

        curr = setup.current_price
        is_long = setup.direction == "LONG"

        # 4H metrics
        rsi_4h = setup.rsi_1h
        ema50_4h = setup.ma50_4h
        ema200_4h = setup.ma50_4h
        if setup.df_4h is not None and not setup.df_4h.empty and "close" in setup.df_4h:
            c4 = setup.df_4h["close"]
            if len(c4) >= 15:
                r4_val = compute_rsi(c4, 14).iloc[-1]
                if r4_val == r4_val:
                    rsi_4h = float(r4_val)
            ema50_4h = float(c4.ewm(span=50, adjust=False).mean().iloc[-1])
            ema200_4h = float(c4.ewm(span=200, adjust=False).mean().iloc[-1])

        # 1H metrics
        ema50_1h = setup.ma50_1h
        ema200_1h = setup.ma50_1h
        if setup.df_1h is not None and not setup.df_1h.empty and "close" in setup.df_1h:
            c1 = setup.df_1h["close"]
            ema50_1h = float(c1.ewm(span=50, adjust=False).mean().iloc[-1])
            ema200_1h = float(c1.ewm(span=200, adjust=False).mean().iloc[-1])

        def _describe_trend(price: float, e50: float, e200: float) -> tuple[str, int]:
            if price > e50 and price > e200:
                return "up (above EMA50 & EMA200)", (2 if is_long else 0)
            if price < e50 and price < e200:
                return "down (below EMA50 & EMA200)", (2 if not is_long else 0)
            if price > e50:
                return "up (above EMA50)", (1 if is_long else 0)
            if price < e50:
                return "down (below EMA50)", (1 if not is_long else 0)
            return "mixed (near EMA50)", 0

        trend_4h, score_4h = _describe_trend(curr, ema50_4h, ema200_4h)
        trend_1h, score_1h = _describe_trend(curr, ema50_1h, ema200_1h)

        # Calculate agreeing signal count out of 12
        score = 3 + score_4h + score_1h
        if (is_long and rsi_4h >= 50) or (not is_long and rsi_4h <= 50):
            score += 2
        if setup.risk_reward >= 2.0:
            score += 1
        agree_count = min(11, max(3, score))

        if agree_count >= 8 and setup.risk_reward >= 2.2:
            conviction_note = "Note: strong 4H alignment, manage risk cleanly."
        else:
            conviction_note = "Note: moderate conviction only, keep size light."

        return {
            "rsi_4h": rsi_4h,
            "trend_4h": trend_4h,
            "trend_1h": trend_1h,
            "agree_count": agree_count,
            "against_count": 0,
            "conviction_note": conviction_note,
        }

    def generate_post_text(self, setup: TradeSetup, post_style: Optional[str] = None) -> str:
        """
        Generates a Binance Square post dynamically styled after top-performing
        competitors (ranging from ultra-short sniper calls to detailed technical multi-TPs).
        Allows choosing a specific post style or auto-rotating.
        """
        base_asset = setup.coin.replace("USDT", "")
        cashtag = f"${base_asset}"
        bias = "Bullish" if setup.direction == "LONG" else "Bearish"
        chosen_style = normalize_post_style(post_style or self.default_post_style)

        # User-defined custom styles always render directly from custom_styles/post_styles.json
        if chosen_style == "custom" or chosen_style.startswith("custom:"):
            logger.info(f"Using user-defined custom post style ({chosen_style}).")
            return self._generate_template_fallback(setup, cashtag, bias, post_style=chosen_style)

        # If Claude API is disabled or not configured, generate competitor template (free)
        if self.disable_api or not self.client or not self.api_key or self.api_key.startswith("your_"):
            logger.info(f"Using competitor template generator (style: {chosen_style}, free mode).")
            return self._generate_template_fallback(setup, cashtag, bias, post_style=chosen_style)

        prompt = self._build_prompt(setup, cashtag, bias, post_style=chosen_style)

        for attempt in range(self.max_retries):
            try:
                logger.info(f"Calling Anthropic API ({self.model}, style: {chosen_style}) - Attempt {attempt + 1}")
                message = self.client.messages.create(
                    model=self.model,
                    max_tokens=300,
                    messages=[{"role": "user", "content": prompt}],
                )

                response_text = message.content[0].text.strip()
                # Enforce no disclaimers, proper trade CTA, and character limit
                response_text = self._enforce_length_and_cta(response_text)

                logger.info(f"Generated AI post ({len(response_text)} chars, style: {chosen_style}):\n{response_text}")
                return response_text

            except RateLimitError as exc:
                delay = self.retry_delay_base * (2 ** attempt) + random.uniform(1.0, 3.0)
                logger.warning(f"Claude API rate limit hit: {exc}. Retrying in {delay:.1f}s...")
                time.sleep(delay)
            except (APIError, Exception) as exc:
                delay = self.retry_delay_base * (2 ** attempt)
                logger.warning(f"Claude API error: {exc}. Retrying in {delay:.1f}s...")
                time.sleep(delay)

        logger.error("Claude API retries exhausted. Falling back to template text.")
        return self._generate_template_fallback(setup, cashtag, bias, post_style=chosen_style)

    def _build_prompt(self, setup: TradeSetup, cashtag: str, bias: str, post_style: str = "auto") -> str:
        base_asset = setup.coin.replace("USDT", "")
        action = "LONG" if setup.direction == "LONG" else "SHORT"
        targets = self._calculate_laddered_targets(setup)

        archetype_name = POST_STYLE_ARCHETYPE_MAP.get(post_style)
        archetype = None
        if archetype_name:
            archetype = next((a for a in COMPETITOR_ARCHETYPES if a["name"] == archetype_name), None)
        if not archetype:
            archetype = random.choice(COMPETITOR_ARCHETYPES)

        reasons_bullet = "\n- ".join(setup.reasons)

        instruction = archetype["prompt_instruction"].format(
            action=action,
            direction=setup.direction,
            direction_lower=setup.direction.lower(),
            cashtag=cashtag,
            base_asset=base_asset,
            bias=bias,
            entry=format_price(setup.current_price),
            entry_low=format_price(setup.entry_low),
            entry_high=format_price(setup.entry_high),
            tp1=format_price(targets["tp1"]),
            tp2=format_price(targets["tp2"]),
            tp3=format_price(targets["tp3"]),
            sl=format_price(setup.stop_loss),
            risk_reward=setup.risk_reward,
            rsi_1h=setup.rsi_1h,
            ma20_1h=setup.ma20_1h,
            key_level=format_price(setup.support_level if setup.direction == "LONG" else setup.resistance_level),
            opponents="bears" if setup.direction == "LONG" else "bulls",
            up_or_down="UP" if setup.direction == "LONG" else "DOWN",
        )

        return f"""
You are a top-tier crypto trader and influencer on Binance Square.
Your objective is to write an authentic, high-converting post about {cashtag} that builds immediate trust and motivates followers to execute the trade directly through this post.

Technical Data:
- Coin: {cashtag} ({setup.coin})
- Bias: {bias} ({setup.direction})
- Current Price: {format_price(setup.current_price)}
- Entry Zone: {format_price(setup.entry_low)} - {format_price(setup.entry_high)}
- TP1: {format_price(targets['tp1'])} | TP2: {format_price(targets['tp2'])} | Final TP: {format_price(targets['tp3'])}
- Stop Loss: {format_price(setup.stop_loss)}
- Risk/Reward: 1:{setup.risk_reward:.1f}
- 1H RSI: {setup.rsi_1h:.1f} | 1H MA20: {setup.ma20_1h:.4f}
- Primary Reasons:
  - {reasons_bullet}

Style & Format Requirements:
{instruction}

Strict Rules:
1. MAXIMUM 560 characters. Mobile-friendly, high engagement.
2. Include cashtag {cashtag} prominently.
3. Absolutely DO NOT include any disclaimer, "Not financial advice", "NFA", or "DYOR".
4. Make sure the post ends with a clear, strong trade Call-to-Action (CTA) encouraging readers to trade now.
"""

    def _clean_disclaimers(self, text: str) -> str:
        """Removes any variation of 'Not financial advice', 'NFA', 'DYOR', etc."""
        disclaimer_patterns = [
            r"(?i)\bthis\s+is\s+not\s+financial\s+advice\.?",
            r"(?i)\bnot\s+financial\s+advice\.?",
            r"(?i)\bnfa\.?",
            r"(?i)\bdyor\.?",
            r"(?i)\bdo\s+your\s+own\s+research\.?",
            r"(?i)\bpersonal\s+market\s+analysis\s+only\.?",
            r"(?i)\beducational\s+content,\s+not\s+investment\s+advice\.?",
        ]
        for pat in disclaimer_patterns:
            text = re.sub(pat, "", text)

        lines = [line.strip() for line in text.split("\n")]
        cleaned_lines = []
        for line in lines:
            if line or (cleaned_lines and cleaned_lines[-1] != ""):
                cleaned_lines.append(line)
        return "\n".join(cleaned_lines).strip()

    def _enforce_length_and_cta(self, text: str, cta: Optional[str] = None) -> str:
        """Strips disclaimers, ensures an actionable trade CTA is present, and caps length at 600 chars."""
        text = self._clean_disclaimers(text)
        chosen_cta = cta or random.choice(CALL_TO_ACTIONS)

        # Check if text already has a strong trade CTA
        has_cta = any(
            phrase in text.lower()
            for phrase in [
                "trade now", "trade on", "trade here", "trade below",
                "open your", "take this trade", "tap below", "let's print",
                "execute trade", "go short", "go long", "lock in gains"
            ]
        )
        if not has_cta:
            text = f"{text}\n\n{chosen_cta}"

        # Enforce max length constraint (600 characters)
        if len(text) > 600:
            cta_suffix = f"\n\n{chosen_cta}"
            max_body_len = 600 - len(cta_suffix)
            if max_body_len > 100:
                text = text[:max_body_len].rsplit(" ", 1)[0] + cta_suffix
            else:
                text = text[:600]

        return text

    def _enforce_length_and_disclaimer(self, text: str) -> str:
        """Backwards compatibility alias for _enforce_length_and_cta without disclaimers."""
        return self._enforce_length_and_cta(text)

    def _generate_template_fallback(
        self,
        setup: TradeSetup,
        cashtag: str,
        bias: str,
        post_style: str = "auto",
    ) -> str:
        """
        Deterministic template generator modeled directly on real high-performing competitor posts.
        Returns the chosen post_style template, or picks a varied template if post_style is 'auto'.
        """
        base_asset = setup.coin.replace("USDT", "")
        direction = setup.direction
        action = "LONG" if direction == "LONG" else "SHORT"
        targets = self._calculate_laddered_targets(setup)

        f_curr = format_price(setup.current_price)
        f_entry_low = format_price(setup.entry_low)
        f_entry_high = format_price(setup.entry_high)
        f_tp1 = format_price(targets["tp1"])
        f_tp2 = format_price(targets["tp2"])
        f_tp3 = format_price(targets["tp3"])
        f_sl = format_price(setup.stop_loss)
        f_ma20 = format_price(setup.ma20_1h)

        key_level_val = setup.support_level if direction == "LONG" else setup.resistance_level
        f_key_level = format_price(key_level_val)
        level_type = "support" if direction == "LONG" else "resistance"
        opponents = "bears" if direction == "LONG" else "bulls"

        # CryptoNexus Structured Signal Plan (creator default format)
        nexus = self._analyze_nexus_signals(setup)
        p_entry_low = format_plain_price(setup.entry_low)
        p_entry_high = format_plain_price(setup.entry_high)
        p_tp1 = format_plain_price(targets["tp1"])
        p_tp2 = format_plain_price(targets["tp2"])
        p_tp3 = format_plain_price(targets["tp3"])
        p_sl = format_plain_price(setup.stop_loss)

        if direction == "SHORT":
            nexus_intro = f"{base_asset} is losing its short-term trend while the daily picture stays mixed."
            nexus_dir_word = "DOWN"
            tp_sign, sl_sign = "-", "+"
            mom_actor = "Sellers"
            rsi_cap = "45" if nexus["rsi_4h"] < 45 else "50"
            plan_a_body = (
                f"If price breaks the recent low, the 4h bearish stack and RSI below {rsi_cap} "
                f"suggest it could drop toward the first target."
            )
            plan_b_body = (
                f"If price reclaims the entry high at {p_entry_high}, "
                f"the short setup fails and I would exit immediately."
            )
        else:
            nexus_intro = f"{base_asset} is building short-term momentum while the daily picture stays mixed."
            nexus_dir_word = "UP"
            tp_sign, sl_sign = "+", "-"
            mom_actor = "Buyers"
            rsi_floor = "55" if nexus["rsi_4h"] > 55 else "50"
            plan_a_body = (
                f"If price breaks the recent high, the 4h bullish stack and RSI above {rsi_floor} "
                f"suggest it could push toward the first target."
            )
            plan_b_body = (
                f"If price loses the entry low at {p_entry_low}, "
                f"the long setup fails and I would exit immediately."
            )

        cryptonexus_post = (
            f"{nexus_intro}\n\n"
            f"{action} {cashtag} /USDT: expecting price to go {nexus_dir_word}\n"
            f"Bias: {action}. Leaning\n\n"
            f"Entry: {p_entry_low}-{p_entry_high}\n"
            f"TP1: {p_tp1} ({tp_sign}{targets['pct_tp1']:.1f}%)\n"
            f"TP2: {p_tp2} ({tp_sign}{targets['pct_tp2']:.1f}%)\n"
            f"TP3: {p_tp3} ({tp_sign}{targets['pct_tp3']:.1f}%)\n"
            f"SL: {p_sl} ({sl_sign}{targets['pct_sl']:.1f}%)\n\n"
            f"Plan: enter only inside the zone, take half at TP1, then move the stop to entry.\n"
            f"{nexus['conviction_note']}\n\n"
            f"Why {action}? {nexus['agree_count']}/12 signals agree, {nexus['against_count']} against.\n"
            f"4h trend {nexus['trend_4h']}\n"
            f"1h trend {nexus['trend_1h']}\n"
            f"{mom_actor} have the momentum (4h RSI {nexus['rsi_4h']:.1f})\n\n"
            f"Plan A:\n"
            f"{plan_a_body}\n\n"
            f"Plan B (invalidation):\n"
            f"{plan_b_body}\n\n"
            f"Where would you place your stop on this trade?\n"
            f"Full setup on the chart below."
        )

        # AI Researcher Multi-Style Pool (Conversational First-Person Liquidity & Market-Structure Setups)
        u_curr = format_usd_price(setup.current_price)
        u_tp1 = format_usd_price(targets["tp1"])
        u_tp2 = format_usd_price(targets["tp2"])
        u_tp3 = format_usd_price(targets["tp3"])
        u_sl = format_usd_price(setup.stop_loss)
        u_key = format_usd_price(key_level_val)
        u_opp_key = format_usd_price(setup.resistance_level if direction == "LONG" else setup.support_level)
        tf_display = "4-hour" if getattr(setup, "timeframe", "1h") == "4h" else "1-hour"
        is_long = (direction == "LONG")

        if is_long:
            ai_researcher_variants = [
                # 1. Potential Liquidity Hunt Long
                (
                    f"I've got my eyes on a potential liquidity hunt on {cashtag} and I'm not letting this setup go unnoticed. 👀\n\n"
                    f"Guys, I'm opening a BIG LONG on {cashtag} here.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Look at the highlighted zone on the chart. {cashtag} has swept down near {u_key}, and sellers are no longer showing the same pressure they had during the drop.\n\n"
                    f"According to my liquidity analysis, there's a solid cluster of short-side liquidity sitting above the current price, especially around the {u_tp1} to {u_tp3} region.\n\n"
                    f"If buyers step back in from here, that upside liquidity could get hunted quickly. My risk is calculated, my invalidation level is clear, and now I'll let the market do its thing.\n\n"
                    f"Let's see if the bears are ready for what's potentially coming."
                ),
                # 2. Sudden Green Candle Setup
                (
                    f"Guys, don't be surprised if {cashtag} suddenly prints a strong green candle from here. 👀\n\n"
                    f"I'm opening a BIG LONG on {cashtag} here.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Looking at the {tf_display} chart, {cashtag} tested support around {u_key} and held it cleanly without breaking down further. That reaction is pretty interesting.\n\n"
                    f"What catches my attention is the heavy pullback we saw earlier, which pulled fresh late shorts into the market. Now there's plenty of upside liquidity sitting above {u_curr}.\n\n"
                    f"I'm taking advantage of this potential bounce with strictly defined risk (1:{setup.risk_reward:.1f} R:R). Let's see how quickly this one plays out."
                ),
                # 3. Contrarian Crowd Reversal Long
                (
                    f"Guys, I don't know why everyone keeps waiting for much lower prices when {cashtag} is already giving us a clean opportunity to buy? 👀\n\n"
                    f"I'm taking a calculated risk and opening a BIG LONG on {cashtag} here.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"According to my liquidity analysis, there's significant short-side liquidity sitting above the current price, particularly around {u_tp2}. I expect that zone to be targeted as sellers get squeezed.\n\n"
                    f"I'm not entering just because of one green candle. I'm focusing on liquidity, positioning around {u_key}, and how smart money traps impatient shorts.\n\n"
                    f"Maybe I'm wrong, but I'd rather follow my own analysis than blindly follow the crowd. Let's see who gets trapped this time."
                ),
                # 4. Panic Dip / Trapped Shorts Long
                (
                    f"Damn, why is everyone going into panic mode after that red move 😨, and here I am opening a BIG LONG on {cashtag}.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"{cashtag} dipped straight into an important {u_key} zone, and I've seen this exact type of price action several times near local bottoms. Sharp drops create fear and invite fresh late shorts.\n\n"
                    f"Now imagine what happens if {cashtag} starts recovering from here instead. Those trapped shorts could add serious buying pressure as they close toward {u_tp1}.\n\n"
                    f"I'm not claiming the macro bottom is locked in, but with invalidation set at {u_sl}, the upside potential looks worth watching. Let's see who panics next, the bulls or the bears."
                ),
                # 5. Scalp / Bounce From Structure Long
                (
                    f"Guys, I'm opening a BIG LONG on {cashtag} here. Something interesting is cooking on this chart. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Look at how fast {cashtag} flushed down without leaving much time for a bounce. Now it's stabilizing near {u_key}, and those lower rejection wicks are exactly what I wanted to see.\n\n"
                    f"Think about how many traders chased shorts near the lows and placed their stops right above {u_opp_key}. Once buyers push through, the recovery move could be much faster than people expect.\n\n"
                    f"Let's see if {cashtag} gives us a clean expansion candle today."
                ),
                # 6. Momentum Shift Long
                (
                    f"Guys, momentum on {cashtag} could shift back up in just a few candles and I'm opening a BIG LONG here. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"After the recent sell-off, {cashtag} reclaimed footing around {u_key} on the {tf_display} timeframe, and sellers are struggling to push it lower.\n\n"
                    f"With short liquidations stacked overhead around {u_tp2} to {u_tp3}, a squeeze can unwind hours of selling in minutes.\n\n"
                    f"Let's see how quickly this one moves. I'm ready, and the risk is defined. {cashtag}"
                ),
            ]
        else:
            ai_researcher_variants = [
                # 1. Potential Liquidity Hunt Short
                (
                    f"I've got my eyes on a potential liquidity hunt on {cashtag} and I'm not letting this setup go unnoticed. 👀\n\n"
                    f"Guys, I'm opening a BIG SHORT on {cashtag} here.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Look at the highlighted zone on the chart. {cashtag} is struggling to hold above {u_key}, and buyers are no longer showing the same strength they had during the push.\n\n"
                    f"According to my analysis, there's a significant pocket of late buyers' liquidity sitting below the current price, especially toward the {u_tp1} to {u_tp3} region.\n\n"
                    f"If selling pressure picks up, that downside liquidity could get hunted fast. My risk is calculated, my invalidation level is clear, and now I'll let the market do its thing.\n\n"
                    f"Let's see if the bulls are ready for what's potentially coming."
                ),
                # 2. Sudden Red Candle Short
                (
                    f"Guys, don't be surprised if {cashtag} suddenly prints a big red candle from here. 👀\n\n"
                    f"I'm opening a BIG SHORT on {cashtag} here.\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Looking at the {tf_display} timeframe, {cashtag} pushed toward {u_key} but failed to sustain that momentum. The rejection is quite interesting, and selling pressure is starting to show.\n\n"
                    f"What makes this setup appealing is the aggressive push we had earlier without a proper pullback. There's potentially plenty of long liquidity sitting below {u_curr}.\n\n"
                    f"I'm simply taking advantage of a potential downside correction with defined risk (1:{setup.risk_reward:.1f} R:R). Let's see how quickly this one plays out."
                ),
                # 3. Bull Trap / Rejection Short
                (
                    f"Guys, I'm opening a BIG SHORT on {cashtag} right here. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Notice how {cashtag} pumped into {u_key} and stalled out almost immediately. That upper rejection looks like a potential bull trap to me.\n\n"
                    f"According to my liquidity analysis, most of the nearby short stops were already swept during the spike, leaving fresh late-buyer stops stacked below toward {u_tp1}.\n\n"
                    f"If {cashtag} loses local support, selling pressure could accelerate quickly. Let's see what happens next."
                ),
                # 4. Scalp Short on Rejection Wicks
                (
                    f"Guys, I'm opening a BIG SHORT on {cashtag} here. Something interesting is cooking on this chart. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"Just look at how aggressively {cashtag} pushed up without giving a clean correction. Now it's struggling around {u_key}, and those rejection wicks are exactly what I wanted to see.\n\n"
                    f"Imagine how many late buyers jumped in near the highs and placed their stops right underneath. Once selling pressure kicks in toward {u_tp1}, the drop can move faster than people expect.\n\n"
                    f"I just want to catch a clean downside swing with defined risk at {u_sl}. Let's see if {cashtag} delivers."
                ),
                # 5. Momentum Shift / Unwind Short
                (
                    f"Guys, the recent push on {cashtag} could unwind in just a few candles and I'm opening a BIG SHORT here. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"On the {tf_display} chart, momentum is fading right below {u_key}, and buyers are struggling to push {cashtag} higher.\n\n"
                    f"Now think about all the leveraged longs sitting below current levels with liquidations stacked toward {u_tp2} and {u_tp3}. Once momentum flips, these pairs can lose hours of gains in minutes.\n\n"
                    f"Let's see how quickly this one moves. Risk is defined. {cashtag}"
                ),
                # 6. Fake Breakout / Unwind Short
                (
                    f"Guys, I'm opening a BIG SHORT on {cashtag} here, and I think the next move could catch a lot of longs off guard. 👀\n\n"
                    f"TP: {u_tp3}\n"
                    f"SL: {u_sl} 👇🏻\n\n"
                    f"They pushed {cashtag} into {u_key}, but look at what happened right after — buyers couldn't sustain the move and price is starting to show weakness.\n\n"
                    f"There's untested liquidity sitting below this rally, particularly around {u_tp1} to {u_tp3}. If this turns out to be a fake breakout, the correction could happen even faster than the push itself.\n\n"
                    f"I don't know how much further they try to stretch it, but with SL clearly set at {u_sl}, this setup is worth watching. Let's see if the analysis plays out again."
                ),
            ]

        ai_researcher_post = random.choice(ai_researcher_variants)

        templates_map = {
            # 0. CryptoNexus Creator Default Format (Structured Signal + Why + Plan A / Plan B)
            "cryptonexus": cryptonexus_post,
            # 0b. AI Researcher Format (Human First-Person Liquidity & Trap Setups - Rotates 6 Styles)
            "ai_researcher": ai_researcher_post,
            # 1. Ultra-Short / Fast Sniper Alert (under 250 chars)
            "sniper": (
                f"🚀 Guys, {action} {cashtag} Now!\n\n"
                f"📍 Entry Current Price: {f_curr}\n\n"
                f"🎯 TP1: {f_tp1}\n"
                f"🎯 TP2: {f_tp2}\n\n"
                f"🛑 Stop Loss: {f_sl}\n\n"
                f"👉 Execute trade on {cashtag} now! 💰"
            ),
            # 2. Danger Zone / Liquidity Trap Breakdown
            "danger_zone": (
                f"{cashtag} IS ENTERING THE CRITICAL DANGER ZONE ... WATCHING FOR THE UNWIND\n\n"
                f"I’m looking for a BIG {direction.upper()} on {cashtag} around this area.\n\n"
                f"📍 Entry: {f_entry_low} - {f_entry_high}\n"
                f"🎯 TP1: {f_tp1}\n"
                f"🎯 TP2: {f_tp2}\n"
                f"🎯 Final Target: {f_tp3}\n"
                f"🛑 SL: {f_sl}\n\n"
                f"Why {direction.lower()} here? Price is stretched at {level_type} ({f_key_level}) after an aggressive {'dump' if direction == 'LONG' else 'pump'}. "
                f"1H RSI ({setup.rsi_1h:.1f}) signals {'seller' if direction == 'LONG' else 'buyer'} exhaustion while liquidity sits {'higher' if direction == 'LONG' else 'lower'}.\n\n"
                f"Trade on {cashtag} here 👇"
            ),
            # 3. Technical Multi-Target Breakdown with % and indicators
            "technical": (
                f"{base_asset} is reacting at key structure on the 1H/4H chart.\n\n"
                f"{'🔴 SHORT' if direction == 'SHORT' else '🟢 LONG'} {cashtag} /USDT\n"
                f"Bias: {bias.upper()} · R:R {setup.risk_reward:.1f}\n\n"
                f"📍 Entry: {f_entry_low} – {f_entry_high}\n"
                f"🎯 TP1: {f_tp1} ({targets['pct_tp1']:.1f}%)\n"
                f"🎯 TP2: {f_tp2} ({targets['pct_tp2']:.1f}%)\n"
                f"🎯 TP3: {f_tp3} ({targets['pct_tp3']:.1f}%)\n"
                f"🛑 SL: {f_sl} ({targets['pct_sl']:.1f}%)\n\n"
                f"• Trend: Price {'below' if bias == 'Bearish' else 'above'} 1H MA20 ({f_ma20})\n"
                f"• Momentum: RSI at {setup.rsi_1h:.1f}\n"
                f"Plan: Lock half at TP1, move stop to entry.\n\n"
                f"👇 Tap below to execute trade on {cashtag}!"
            ),
            # 4. Conversational Community Hook & Question
            "conversational": (
                f"guys, have you seen what’s happening with {cashtag} ? 🚨\n\n"
                f"Price made an aggressive push into {f_key_level}, but momentum is showing clear exhaustion on 1H/4H. "
                f"I'm not convinced {opponents} can hold this level.\n\n"
                f"Here’s what I’m watching right now 👇\n"
                f"Setup on {cashtag}:\n"
                f"📍 Entry: {f_entry_low} - {f_entry_high}\n"
                f"🛑 SL: {f_sl}\n"
                f"🎯 Targets: {f_tp1} ➔ {f_tp2} ➔ {f_tp3}\n\n"
                f"Are the {opponents} running out of fuel? 👇\n"
                f"Trade {cashtag} below! 🔥"
            ),
            # 5. Clean Snappy Trading Idea + Widget CTA
            "clean": (
                f"{cashtag} BIG {direction.upper()} : {base_asset} is testing key {level_type}, and a clean {'bounce' if direction == 'LONG' else 'rejection'} here "
                f"triggers another sharp move toward {'higher targets' if direction == 'LONG' else 'lower support'}!\n\n"
                f"Trading Setup {direction.upper()} {cashtag}:\n"
                f"📍 Entry: {f_entry_low} - {f_entry_high}\n"
                f"🛑 SL: {f_sl}\n"
                f"🎯 TP1: {f_tp1}\n"
                f"🎯 TP2: {f_tp2}\n"
                f"🎯 TP3: {f_tp3}\n\n"
                f"Trade {cashtag} here :👇"
            ),
            # 6. Whale / Order Book Trap Conviction
            "whale": (
                f"{cashtag} The harder they {'dump' if direction == 'LONG' else 'pump'} it into {level_type}, the harder the reversal! "
                f"That’s how big players trap late retail before the real trend expansion.\n\n"
                f"High Conviction {direction.upper()} Setup:\n"
                f"📍 Entry Zone: {f_entry_low} - {f_entry_high}\n"
                f"🎯 TP: {f_tp3}\n"
                f"🛑 SL: {f_sl} (R:R {setup.risk_reward:.1f})\n\n"
                f"Don't fight the smart money. Just go {direction.lower()} on {cashtag} and lock in gains! ⚡"
            ),
            # 7. Big Reversal / Flush Recovery Long/Short
            "reversal": (
                f"I’m going to open a BIG {direction.upper()} on {cashtag} here.\n\n"
                f"📍 Entry: {f_entry_low} - {f_entry_high}\n"
                f"🎯 TP: {f_tp3}\n"
                f"🛑 SL: {f_sl} 👇\n\n"
                f"Look at the chart: after that heavy move, {cashtag} is finally holding structure at {f_key_level} instead of {'breaking down' if direction == 'LONG' else 'breaking higher'}. "
                f"Risk-to-reward (1:{setup.risk_reward:.1f}) is prime and {opponents} are exhausted.\n\n"
                f"The {'flush' if direction == 'LONG' else 'pump'} already happened. Now let's catch the recovery wave!\n"
                f"Trade {cashtag} now! 🚀"
            ),
        }

        canonical_style = normalize_post_style(post_style)
        if canonical_style == "custom" or canonical_style.startswith("custom:"):
            custom_name = canonical_style.split(":", 1)[1] if ":" in canonical_style else "default"
            custom_templates = load_custom_post_templates(custom_name)
            if custom_templates:
                chosen_tpl = random.choice(custom_templates)
                ctx = _SafeFormatDict(
                    cashtag=cashtag,
                    coin=setup.coin,
                    base_asset=base_asset,
                    direction=direction.upper(),
                    direction_lower=direction.lower(),
                    action=action,
                    bias=bias,
                    entry=f_curr,
                    entry_low=f_entry_low,
                    entry_high=f_entry_high,
                    tp1=f_tp1,
                    tp2=f_tp2,
                    tp3=f_tp3,
                    sl=f_sl,
                    p_entry_low=p_entry_low,
                    p_entry_high=p_entry_high,
                    p_tp1=p_tp1,
                    p_tp2=p_tp2,
                    p_tp3=p_tp3,
                    p_sl=p_sl,
                    pct_tp1=targets["pct_tp1"],
                    pct_tp2=targets["pct_tp2"],
                    pct_tp3=targets["pct_tp3"],
                    pct_sl=targets["pct_sl"],
                    risk_reward=setup.risk_reward,
                    rsi_1h=setup.rsi_1h,
                    rsi_4h=nexus["rsi_4h"],
                    ma20_1h=f_ma20,
                    key_level=f_key_level,
                    level_type=level_type,
                    opponents=opponents,
                    timeframe=getattr(setup, "timeframe", "1h"),
                    timeframe_upper=str(getattr(setup, "timeframe", "1h")).upper(),
                )
                return chosen_tpl.format_map(ctx).strip()
            logger.warning(f"No custom post template found for '{custom_name}'. Falling back to cryptonexus.")
            return templates_map["cryptonexus"]
        if canonical_style in templates_map:
            return templates_map[canonical_style]
        return random.choice(list(templates_map.values()))
