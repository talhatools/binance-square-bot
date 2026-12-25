"""Generates 3 professional, branded PDF documentation manuals in docs/:
1. docs/01_Complete_Bot_Guide_A_to_Z.pdf
2. docs/02_AI_Developer_Handover_Guide.pdf
3. docs/03_Buyer_User_Manual.pdf
"""
from pathlib import Path
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    PageBreak,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

# Brand palette (Binance Dark Gold + Slate)
GOLD = colors.HexColor("#F0B90B")
DARK = colors.HexColor("#131722")
SLATE = colors.HexColor("#1E2329")
ACCENT_GREEN = colors.HexColor("#0ECB81")
ACCENT_BLUE = colors.HexColor("#2962FF")
TEXT = colors.HexColor("#1F2937")
MUTED = colors.HexColor("#4B5563")
BORDER = colors.HexColor("#D1D5DB")
BG_LIGHT = colors.HexColor("#F9FAFB")
BG_CODE = colors.HexColor("#F3F4F6")
BG_GOLD_TINT = colors.HexColor("#FFFBEB")


def make_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=30,
            textColor=colors.white,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverSub",
            fontName="Helvetica",
            fontSize=11.5,
            leading=16,
            textColor=colors.HexColor("#E5E7EB"),
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="H1",
            fontName="Helvetica-Bold",
            fontSize=14.5,
            leading=19,
            textColor=DARK,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="H2",
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#9A6700"),
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            fontName="Helvetica",
            fontSize=9.3,
            leading=13.5,
            textColor=TEXT,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BulletItem",
            fontName="Helvetica",
            fontSize=9.1,
            leading=13,
            textColor=TEXT,
            leftIndent=14,
            bulletIndent=5,
            spaceAfter=3,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CodeBlock",
            fontName="Courier",
            fontSize=7.8,
            leading=10.8,
            textColor=DARK,
            backColor=BG_CODE,
            borderColor=BORDER,
            borderWidth=0.6,
            borderPadding=6,
            spaceBefore=4,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Callout",
            fontName="Helvetica",
            fontSize=8.9,
            leading=12.8,
            textColor=colors.HexColor("#78350F"),
            backColor=BG_GOLD_TINT,
            borderColor=GOLD,
            borderWidth=0.9,
            borderPadding=6,
            spaceBefore=5,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CellText",
            fontName="Helvetica",
            fontSize=8.1,
            leading=10.8,
            textColor=TEXT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CellHead",
            fontName="Helvetica-Bold",
            fontSize=8.3,
            leading=10.8,
            textColor=colors.white,
        )
    )
    return styles


def cover_banner(title: str, subtitle: str, badge: str, styles):
    data = [
        [Paragraph(f'<font color="#F0B90B"><b>{badge}</b></font>', styles["CoverSub"])],
        [Paragraph(title, styles["CoverTitle"])],
        [Paragraph(subtitle, styles["CoverSub"])],
        [
            Paragraph(
                f'<font size="8.5" color="#9CA3AF">Version 2.0 Commercial | Generated {datetime.now(timezone.utc).strftime("%Y-%m-%d")} | Talha Sniper Automation Suite</font>',
                styles["CoverSub"],
            )
        ],
    ]
    tbl = Table(data, colWidths=[176 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), DARK),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (0, 0), 16),
                ("BOTTOMPADDING", (0, -1), (0, -1), 16),
                ("LINEBELOW", (0, -1), (-1, -1), 3, GOLD),
            ]
        )
    )
    return tbl


def make_table(headers, rows, col_widths_mm, styles):
    data = [[Paragraph(h, styles["CellHead"]) for h in headers]]
    for r in rows:
        data.append([Paragraph(str(c), styles["CellText"]) for c in r])
    tbl = Table(data, colWidths=[w * mm for w in col_widths_mm], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SLATE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def add_header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    if doc.page > 1:
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(17 * mm, h - 13 * mm, w - 17 * mm, h - 13 * mm)
        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(17 * mm, h - 10.5 * mm, doc.title)
        canvas.drawRightString(w - 17 * mm, h - 10.5 * mm, "Binance Square Auto-Posting Bot")
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(17 * mm, 13 * mm, w - 17 * mm, 13 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(17 * mm, 9 * mm, "Confidential Documentation - Talha Sniper Automation Suite")
    canvas.drawRightString(w - 17 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_doc(filename: str, title: str, story):
    path = DOCS_DIR / filename
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="Talha Sniper",
    )
    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
    return path


def bullet(text: str, styles):
    return Paragraph(text, styles["BulletItem"], bulletText="\u2022")


def code(text: str, styles):
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
    return Paragraph(safe, styles["CodeBlock"])


def section(title: str, styles):
    return [
        Paragraph(title, styles["H1"]),
        HRFlowable(width="100%", thickness=1.2, color=GOLD, spaceBefore=0, spaceAfter=6),
    ]


# ---------------------------------------------------------------------------
# PDF 1: COMPLETE A-TO-Z BOT GUIDE (OWNER / MASTER MANUAL)
# ---------------------------------------------------------------------------
def build_pdf_1(styles):
    s = []
    s.append(
        cover_banner(
            "Complete Bot Guide (A to Z)",
            "Master Owner Manual: Architecture, Multi-Account Posting, GitHub Actions Cloud Automation, "
            "Hostinger Cron, Custom Styles, Licensing, Standalone EXE Packaging & Portfolio Summary.",
            "DOCUMENT 01  |  MASTER OWNER GUIDE",
            styles,
        )
    )
    s.append(Spacer(1, 10))

    s += section("1. What Is This Bot?", styles)
    s.append(
        Paragraph(
            "The <b>Binance Square Automated Posting Bot</b> is a production-ready, zero-cost cloud/desktop automation "
            "system written in Python 3.11. It continuously scans liquid Binance Futures USDT pairs ($15M+ 24h volume), "
            "runs deterministic multi-timeframe (1H/4H) technical analysis, generates realistic TradingView-in-Binance "
            "candlestick charts, writes high-converting posts across multiple creator styles, and publishes directly "
            "to one or more Binance Square creator accounts via the official <b>Binance Square OpenAPI</b>.",
            styles["Body"],
        )
    )
    s.append(
        make_table(
            ["Capability", "How It Works"],
            [
                ["Market Scanner", "Scans active USDT pairs via Binance Futures/Spot API with Gate.io & MEXC fallbacks (handles HTTP 451 geo-blocks on GitHub runners)."],
                ["Volume Filter", "Default MIN_24H_QUOTE_VOLUME = 15,000,000 USDT ($15M+), customizable per run or env var."],
                ["Technical Analysis", "Rule-based RSI(14), ATR, MA20/MA50, EMA50/EMA200, swing support/resistance, and strict R:R LONG/SHORT/NO_TRADE filtering."],
                ["Chart Engine", "Multiple renderers including 1:1 TradingView-in-Binance clean charts, AI Researcher 3-variant rotating charts, custom JSON themes, and direct custom images."],
                ["Post Copywriting", "Zero-cost built-in templates (cryptonexus, ai_researcher, technical, clean, sniper, conversational, danger_zone, whale, reversal, custom) plus optional Claude API."],
                ["Multi-Account Support", "Account 1 posts every 15 minutes; Account 2 runs hourly via integrated 55m SQLite cache guard with independent DB history & branding."],
                ["Signal Tracking", "Tracks published entries/TP/SL in SQLite and computes TARGET_HIT / STOP_HIT win-rate and realized PnL %."],
                ["Commercial Packaging", "Supports standalone Windows .EXE builds (no Python required, hidden code) with SHA-256 single-account lock or signed offline TS1 keys."],
            ],
            [42, 134],
            styles,
        )
    )

    s += section("2. End-to-End Automation Pipeline", styles)
    s.append(
        code(
            "Step 1: Account Lock / Optional License Check\n"
            "Step 2: Daily Post Limit Guard (max 100/day, prevents API error 220009)\n"
            "Step 3: Market Scan ($15M+ 24h Futures volume, cooldown check)\n"
            "Step 4: Multi-TF Analysis (1h & 4h klines -> LONG / SHORT / NO_TRADE)\n"
            "Step 5: Chart Generation (cryptonexus / ai_researcher / custom / custom_image)\n"
            "Step 6: Copy Drafting (template style or optional Claude API)\n"
            "Step 7: Binance Square OpenAPI Upload (presigned URL -> S3 PUT -> status poll -> /content/add)\n"
            "Step 8: SQLite Recording (data/square_bot.db) + Step Summary + Telegram/Webhook Alerts",
            styles,
        )
    )

    s += section("3. Post & Chart Styles Catalog", styles)
    s.append(
        make_table(
            ["Style Key", "Type", "Description"],
            [
                ["cryptonexus", "Post & Chart", "Account 1 Default. Structured Plan A/B text (no emojis) + 1:1 clean TradingView-in-Binance chart with Position Tool & directional arrow box."],
                ["ai_researcher", "Post & Chart", "Account 2 Default. 6 rotating human first-person liquidity/trap post styles + 3 rotating 1:1 TV-in-Binance chart variants (impulse bar, price range, golden zone + white arrow)."],
                ["custom / custom:<name>", "Post & Chart", "User-defined JSON templates in custom_styles/post_styles.json and themes in custom_styles/chart_styles.json (supports rotation & 1:1 or 16:9)."],
                ["custom_image", "Chart Only", "Posts a static/coin-specific image from custom_charts/ or CUSTOM_CHART_IMAGE URL/path."],
                ["technical", "Post", "Multi-TF structure breakdown with TP1/TP2/TP3 %, MA20, RSI, and R:R."],
                ["clean", "Post", "Concise high-impact setup card with Entry, SL, TP1-TP3 and widget CTA."],
                ["sniper", "Post", "Ultra-short mobile trade call (under 250 chars)."],
                ["conversational", "Post", "Community story + question hook for comments/engagement."],
                ["danger_zone / whale / reversal", "Post", "Liquidity exhaustion, smart-money trap, and contrarian bounce templates."],
                ["sada / mobile / tradingview / competitor", "Chart", "Classic Binance desktop clean, mobile portrait, TradingView Pro RSI panel, and competitor trendline charts."],
            ],
            [40, 24, 112],
            styles,
        )
    )

    s.append(PageBreak())
    s += section("4. GitHub Actions Cloud Automation ($0 Cost)", styles)
    s.append(
        Paragraph(
            "Running on a <b>public GitHub repository</b> gives unlimited free GitHub Actions minutes while keeping all "
            "Binance API keys strictly hidden inside encrypted <b>Repository Secrets</b>.",
            styles["Body"],
        )
    )
    s.append(
        make_table(
            ["Workflow File", "Purpose", "Default Schedule / Trigger"],
            [
                [".github/workflows/binance_posting.yml", "Account 1 (every 15m) + integrated Account 2 hourly job (publish_post_acc2 with 55m cadence guard).", "Hostinger cron every 15m via workflow_dispatch + backup GitHub cron."],
                [".github/workflows/binance_posting_account2.yml", "Dedicated manual 1-click backup workflow for Account 2 (workflow_dispatch).", "Manual trigger only (no duplicate schedule)."],
                [".github/workflows/preview_post_style.yml", "Preview any post style dummy text (including ai_researcher & custom) in GitHub Step Summary.", "Manual trigger only."],
            ],
            [62, 74, 40],
            styles,
        )
    )
    s.append(Paragraph("Required GitHub Repository Secrets", styles["H2"]))
    s.append(bullet("<b>BINANCE_SQUARE_OPENAPI_KEY</b> — Account 1 Square OpenAPI key (Posting permission ONLY).", styles))
    s.append(bullet("<b>BINANCE_SQUARE_OPENAPI_KEY_2</b> — Account 2 Square OpenAPI key (Posting permission ONLY).", styles))
    s.append(bullet("<b>WATERMARK_TEXT / WATERMARK_TEXT_2</b> (optional) — Custom channel name for charts.", styles))
    s.append(bullet("<b>TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID / ALERT_WEBHOOK_URL</b> (optional) — Error & post alerts.", styles))

    s.append(Paragraph("Optional GitHub Repository Variables (Permanent Overrides)", styles["H2"]))
    s.append(
        make_table(
            ["Variable", "Default", "Example"],
            [
                ["CHART_STYLE / CHART_STYLE_2", "cryptonexus / ai_researcher", "custom, custom:gold_dark, custom_image"],
                ["POST_STYLE / POST_STYLE_2", "cryptonexus / ai_researcher", "custom, custom:short_vip, technical, auto"],
                ["CHART_TIMEFRAME", "auto", "auto, 1h, 4h"],
                ["MIN_24H_QUOTE_VOLUME", "15000000", "15000000 ($15M+), 25000000 ($25M+)"],
                ["CUSTOM_CHART_IMAGE / CUSTOM_CHART_IMAGE_2", "(empty)", "custom_charts/default.png or https://..."],
                ["CUSTOM_POST_TEMPLATE / CUSTOM_POST_TEMPLATE_2", "(empty)", "Inline custom template string"],
            ],
            [66, 46, 64],
            styles,
        )
    )

    s.append(Paragraph("Reliable Hostinger Cron Trigger", styles["H2"]))
    s.append(
        Paragraph(
            "GitHub's native cron schedule can lag or skip runs. A single external trigger hitting workflow "
            "<b>388893698</b> (binance_posting.yml) every 15 minutes drives <b>both Account 1 (every 15m)</b> "
            "and <b>Account 2 (automatically every ~60m via the 55m guard)</b>. Store your GitHub token privately "
            "and never commit it to a public repo.",
            styles["Body"],
        )
    )
    s.append(
        code(
            'curl -s -X POST -u "YOUR_GITHUB_USER:YOUR_GITHUB_TOKEN" \\\n'
            '  https://api.github.com/repos/talhatools/binance-square-bot/actions/workflows/388893698/dispatches \\\n'
            '  -d \'{"ref":"main"}\'',
            styles,
        )
    )

    s += section("5. How to Change Time, Volume, Styles & Limits", styles)
    s.append(Paragraph("A. Change Account 2 Posting Interval (1h -> 30m, 2h, 3h, etc.)", styles["H2"]))
    s.append(
        Paragraph(
            "Open <b>.github/workflows/binance_posting.yml</b> (around line 227 inside <b>publish_post_acc2</b>) and edit "
            "the <b>elapsed &gt;= 3300</b> threshold. Because Account 1's Hostinger cron triggers every 15 minutes, set the "
            "threshold slightly below your target interval (2-5 min buffer) so runs never miss a cycle:",
            styles["Body"],
        )
    )
    s.append(
        make_table(
            ["Desired Account 2 Interval", "Line to Set in binance_posting.yml", "Notes"],
            [
                ["Every 15 minutes", "elapsed >= 0  (or 600)", "Matches Account 1 speed."],
                ["Every 30 minutes", "elapsed >= 1500", "25 min guard buffer."],
                ["Every 45 minutes", "elapsed >= 2400", "40 min guard buffer."],
                ["Every 1 hour (Current)", "elapsed >= 3300", "55 min guard buffer."],
                ["Every 2 hours", "elapsed >= 6900", "115 min guard buffer."],
                ["Every 3 hours", "elapsed >= 10500", "175 min guard buffer."],
            ],
            [48, 66, 62],
            styles,
        )
    )

    s.append(Paragraph("B. Change Account 1 Posting Interval", styles["H2"]))
    s.append(bullet("<b>Cloud (Hostinger Cron):</b> Change your Hostinger cron schedule (e.g., */15 * * * * for 15m, */30 * * * * for 30m, or 0 * * * * for 1h). Note: Account 2 cannot run faster than Account 1's cron interval.", styles))
    s.append(bullet("<b>Local Windows:</b> Change POST_INTERVAL_MINUTES in .env or enter a custom interval when starting start_bot.bat.", styles))

    s.append(Paragraph("C. Change Minimum 24h Futures Volume ($15M+ default)", styles["H2"]))
    s.append(bullet("<b>GitHub (No Code Edit):</b> Repo Settings -> Secrets and variables -> Actions -> <b>Variables</b> -> add/edit <b>MIN_24H_QUOTE_VOLUME</b> (e.g., 15000000 for $15M+, 25000000 for $25M+, 50000000 for $50M+).", styles))
    s.append(bullet("<b>Manual Single Run:</b> Actions tab -> Run workflow -> fill <b>min_volume_millions</b> (e.g., 20).", styles))
    s.append(bullet("<b>Local .env:</b> Edit MIN_24H_QUOTE_VOLUME=15000000 and restart the bot.", styles))
    s.append(bullet("<b>Account 2 Hardcoded Env:</b> In binance_posting.yml under publish_post_acc2, update MIN_24H_QUOTE_VOLUME: \"15000000\" (and line 92 of binance_posting_account2.yml for manual runs).", styles))

    s.append(Paragraph("D. Quick Reference: Where to Change Other Settings", styles["H2"]))
    s.append(
        make_table(
            ["Setting", "GitHub Location", "Local PC Location"],
            [
                ["Account 1 Post / Chart Style", "Variables: POST_STYLE / CHART_STYLE", ".env: POST_STYLE / CHART_STYLE"],
                ["Account 2 Post / Chart Style", "Variables: POST_STYLE_2 / CHART_STYLE_2", "Workflow binance_posting.yml (acc2 env)"],
                ["Coin Cooldown Hours", "binance_posting.yml: COOLDOWN_HOURS (3h / 4h)", ".env: COOLDOWN_HOURS"],
                ["Daily Post Limit", "binance_posting.yml: DAILY_POST_LIMIT (max 100)", ".env: DAILY_POST_LIMIT"],
                ["Chart Timeframe (auto/1h/4h)", "Variables: CHART_TIMEFRAME", ".env: CHART_TIMEFRAME"],
                ["Custom Post / Chart Template", "custom_styles/post_styles.json & chart_styles.json", "Same JSON files in folder"],
                ["Direct Custom Chart Image", "custom_charts/ or Variable CUSTOM_CHART_IMAGE", "custom_charts/ or .env CUSTOM_CHART_IMAGE"],
            ],
            [48, 70, 58],
            styles,
        )
    )

    s += section("6. Local Windows Commands & Commercial Packaging", styles)
    s.append(
        code(
            "# Run 1 live cycle immediately\n"
            "python main.py --run-once\n\n"
            "# Test without publishing (simulation)\n"
            "python main.py --run-once --dry-run\n\n"
            "# Preview post styles locally\n"
            "python main.py --dummy-style ai_researcher --coin BTC\n"
            "python main.py --dummy-style custom --coin ETH\n\n"
            "# View win-rate stats, history & daily summary\n"
            "python main.py --stats\n"
            "python main.py --history\n"
            "python main.py --summary\n\n"
            "# Build Account-Locked Standalone Windows .EXE for a Buyer (No Python, No Source Code)\n"
            "python -m pip install pyinstaller\n"
            'python scripts/build_buyer_exe.py --bind-api-key "BUYER_API_KEY" --buyer "Ali"\n\n'
            "# Optional: Manage SQLite or Signed Offline License Keys (TS1...)\n"
            'python scripts/manage_licenses.py create --days 30 --buyer "Sara" --plan monthly\n'
            'python scripts/manage_licenses.py create-signed --days 30 --buyer "Ali" --bind-api-key "API" --secret "YOUR_SECRET"',
            styles,
        )
    )

    s += section("7. Error Codes & Troubleshooting", styles)
    s.append(
        make_table(
            ["Code / Symptom", "Cause", "Fix"],
            [
                ["220003", "Missing/invalid Square OpenAPI Key", "Verify BINANCE_SQUARE_OPENAPI_KEY secret or .env value (Posting permission only)."],
                ["220004", "Unauthorized / IP or permission error", "Regenerate Square OpenAPI Key with Posting enabled; avoid Withdrawal/Trading flags."],
                ["220009", "Daily 100-post limit reached", "Bot skips gracefully until UTC midnight resets."],
                ["HTTP 451", "Binance Futures geo-blocked on runner IP", "Handled automatically via built-in Gate.io & MEXC kline fallbacks."],
                ["Account lock mismatch", "Buyer .EXE used with different API key", "Expected anti-resell behavior; rebuild with buyer's authorized key."],
                ["License EXPIRED / REVOKED", "Key duration ended or admin revoked", "Extend/renew key via scripts/manage_licenses.py."],
            ],
            [38, 56, 82],
            styles,
        )
    )

    s += section("8. Resume / Portfolio Highlights (Copy-Paste Ready)", styles)
    s.append(
        Paragraph(
            "<b>Project Title:</b> Autonomous Multi-Account Binance Square Content &amp; Chart Automation Platform (Python, GitHub Actions, SQLite, Matplotlib)",
            styles["Callout"],
        )
    )
    s.append(bullet("Engineered an end-to-end algorithmic social publishing pipeline scanning liquid Binance Futures markets ($15M+ 24h volume) with Gate.io/MEXC failover resilience.", styles))
    s.append(bullet("Built a multi-timeframe (1H/4H) technical analysis engine (RSI, ATR, MA/EMA stacks, swing S/R, R:R scoring) with SQLite cooldown deduplication and TP/SL hit-rate tracking.", styles))
    s.append(bullet("Designed a TradingView-faithful chart rendering suite (mplfinance + matplotlib) featuring adaptive timeframe selection, Y-axis pill collision guards, and rotating annotation themes.", styles))
    s.append(bullet("Implemented commercial distribution tooling: JSON-driven custom post/chart themes, SHA-256 single-account locked PyInstaller .EXE packaging, and HMAC-SHA256 signed offline license keys with Binance UTC clock-cheat protection.", styles))
    s.append(bullet("Automated 24/7 zero-cost cloud deployment across dual Binance Square accounts using GitHub Actions workflows, isolated SQLite caches, and automated unit tests (24 passing pytest tests).", styles))

    return build_doc("01_Complete_Bot_Guide_A_to_Z.pdf", "Complete Bot Guide (A to Z)", s)


# ---------------------------------------------------------------------------
# PDF 2: AI DEVELOPER HANDOVER GUIDE (FOR ANTIGRAVITY / CLAUDE / GPT)
# ---------------------------------------------------------------------------
def build_pdf_2(styles):
    s = []
    s.append(
        cover_banner(
            "AI Developer Handover Guide",
            "Complete Architecture & Extension Blueprint. Hand this PDF directly to Antigravity, Claude, GPT, or Cursor "
            "before requesting any edit, bug fix, or new feature so the AI instantly understands the entire codebase.",
            "DOCUMENT 02  |  AI / DEVELOPER BLUEPRINT",
            styles,
        )
    )
    s.append(Spacer(1, 10))

    s += section("1. Repository File Map", styles)
    s.append(
        make_table(
            ["Path", "Responsibility / Key Symbols"],
            [
                ["main.py", "CLI entrypoint: --run-once, --dry-run, --force, --coin, --min-volume, --chart-style, --post-style, --timeframe, --interval, --preview-styles, --dummy-style, --stats, --history, --summary, --track-signals."],
                ["config/settings.py", "Dataclass Settings + get_settings(). Loads .env via python-dotenv. Defaults: min_24h_quote_volume=15M, chart_style='cryptonexus', post_style='cryptonexus', chart_timeframe='auto', enforce_license=False."],
                ["src/bot.py", "PostingBot orchestrator: _check_account_lock(), optional license check (SQLite or TS1 signed), daily limit, scanner, analyzer, chart_gen, ai_writer, publisher, DB save."],
                ["src/binance_client.py", "Public market data client (24h tickers + 1h/4h klines) with multi-exchange fallback (Binance -> Gate.io -> MEXC)."],
                ["src/market_scanner.py", "Filters USDT pairs by MIN_24H_QUOTE_VOLUME & cooldown, scores momentum candidates, provides compute_rsi()."],
                ["src/technical_analysis.py", "TechnicalAnalyzer.analyze() -> TradeSetup dataclass (direction, entry_low/high, target_price, stop_loss, risk_reward, rsi_1h, ma20_1h, ma50_1h, ma50_4h, support/resistance, df_1h/df_4h)."],
                ["src/chart_generator.py", "ChartGenerator: _choose_best_timeframe(), _render_tv_binance_clean() (modes: cryptonexus, ai_researcher, custom), _resolve_custom_chart_image(), plus legacy renderers (vegas, mobile, sada, binance, tradingview)."],
                ["src/ai_writer.py", "AIWriter + normalize_post_style() + load_custom_post_templates() + get_sample_posts(). Supports cryptonexus, ai_researcher (6 rotating styles/dir), custom/custom:<name>, and 7 competitor templates."],
                ["src/square_publisher.py", "Official Binance Square OpenAPI client: /image/presignedUrl -> S3 PUT -> /image/imageStatus polling -> /content/add (504 handled safely)."],
                ["src/database.py", "SQLiteDatabase (data/square_bot.db): posts table, cooldown check, daily count, history, summary, open signals."],
                ["src/performance_tracker.py", "Evaluates pending signals against live candles to mark TARGET_HIT / STOP_HIT and calculate PnL %."],
                ["src/license_manager.py", "LicenseManager (SQLite $0 keys) + create_signed_key() / verify_signed_key() (HMAC-SHA256 TS1 keys + Binance UTC clock guard)."],
                ["src/notifier.py", "Optional Discord/Slack webhook and Telegram Bot notifications."],
                ["custom_styles/ & custom_charts/", "User-editable post_styles.json, chart_styles.json, and static/rotating custom images."],
                ["scripts/build_buyer_exe.py", "PyInstaller --onedir packager embedding config/_account_lock.py (SHA-256 hash of buyer API key; temp module removed in finally)."],
                ["scripts/manage_licenses.py", "Admin CLI for creating, listing, checking, extending, revoking, and resetting both SQLite and TS1 signed keys."],
                ["scripts/package_for_client.py", "Clean source ZIP packager (includes python.bat, custom_styles/, custom_charts/; excludes admin scripts, .env, logs, data)."],
                [".github/workflows/", "binance_posting.yml (Account 1 15m + Account 2 55m-guarded hourly job), binance_posting_account2.yml (manual backup), preview_post_style.yml."],
            ],
            [52, 124],
            styles,
        )
    )

    s += section("2. Key Architectural Contracts & Invariants", styles)
    s.append(bullet("<b>Never break existing owner defaults:</b> Account 1 uses CHART_STYLE=cryptonexus & POST_STYLE=cryptonexus. Account 2 uses CHART_STYLE=ai_researcher & POST_STYLE=ai_researcher. Keep ENFORCE_LICENSE=false by default.", styles))
    s.append(bullet("<b>No center BINANCE watermark on default 1:1 charts:</b> The user explicitly rejected center watermarks and extra MA/EMA/RSI/Vol panels on cryptonexus & ai_researcher charts.", styles))
    s.append(bullet("<b>Y-axis tick collision guard:</b> _render_tv_binance_clean() hides grey tick labels within 5.5% of y_span of any colored price pill. Keep this intact when adding new overlays.", styles))
    s.append(bullet("<b>Account isolation on GitHub Actions:</b> Account 1 uses cache prefix square-bot-db- and Account 2 uses square-bot-db-acc2-. Do not merge them.", styles))
    s.append(bullet("<b>No cross-account EXCLUDE_COINS filter:</b> Intentionally removed because Account 1 posts every 15m and Account 2 posts hourly on Futures markets.", styles))
    s.append(bullet("<b>Custom styles use _SafeFormatDict:</b> Unknown {placeholders} in user JSON templates never raise KeyError.", styles))
    s.append(bullet("<b>Security rule:</b> Never commit .env, personal API keys, config/_account_lock.py, config/_license_secret.py, or GitHub tokens into version control.", styles))

    s.append(PageBreak())
    s += section("3. Exact Extension Recipes (For Future Edits)", styles)
    s.append(Paragraph("A. Adding a New Post Style", styles["H2"]))
    s.append(bullet("Add an archetype dict to COMPETITOR_ARCHETYPES and map key in POST_STYLE_ARCHETYPE_MAP (src/ai_writer.py).", styles))
    s.append(bullet("Add alias normalization inside normalize_post_style() and template entry in templates_map inside _generate_template_fallback().", styles))
    s.append(bullet("Expose in get_sample_posts(), .github/workflows/binance_posting.yml, preview_post_style.yml, index.html, and tests/test_ai_writer.py.", styles))

    s.append(Paragraph("B. Adding a New Chart Style", styles["H2"]))
    s.append(bullet("Add renderer method or mode branch in ChartGenerator.generate_chart() (src/chart_generator.py).", styles))
    s.append(bullet("Note: main.py --chart-style accepts any string (no rigid choices restriction) so custom:<name> works cleanly.", styles))
    s.append(bullet("Add the style option to GitHub workflow dropdowns and add a smoke test in tests/test_chart_generator.py.", styles))

    s.append(Paragraph("C. Changing Posting Frequency / Volume / Account Count", styles["H2"]))
    s.append(bullet("Minimum 24h Futures volume is controlled by MIN_24H_QUOTE_VOLUME (default 15000000 = $15M+).", styles))
    s.append(bullet("Account 2 cadence guard is in .github/workflows/binance_posting.yml step 'Check Account 2 Hourly Cadence (55m Guard)' using elapsed >= 3300 seconds.", styles))
    s.append(bullet("To add Account 3, duplicate the publish_post_acc2 job with a new secret (BINANCE_SQUARE_OPENAPI_KEY_3) and cache prefix (square-bot-db-acc3-).", styles))

    s += section("4. Testing & Environment Notes", styles)
    s.append(
        code(
            "# Compile check (fast)\n"
            "python -m compileall -q src config scripts tests main.py\n\n"
            "# Full test suite (24 tests)\n"
            "python -m pytest tests/ -v\n\n"
            "# Fast non-pandas subset\n"
            "python -m pytest tests/test_account_lock.py tests/test_license_manager.py tests/test_database.py tests/test_square_publisher.py -v\n\n"
            "# Git push note on Windows (if libcurl-4.dll missing in default PATH)\n"
            "$env:PATH = 'C:\\Program Files\\Git\\mingw64\\bin;C:\\Program Files\\Git\\cmd;' + $env:PATH; git push origin main",
            styles,
        )
    )

    s += section("5. Copy-Paste Prompt for Future AI Sessions", styles)
    s.append(
        Paragraph(
            "\"Read the attached 02_AI_Developer_Handover_Guide.pdf carefully. Follow all repository invariants "
            "(keep Account 1 on cryptonexus, Account 2 on ai_researcher, $15M+ volume, isolated cache prefixes, "
            "no center watermarks on 1:1 charts, and never commit secrets). Here is the exact change I want: "
            "[DESCRIBE YOUR FEATURE OR FIX]. After editing, run python -m pytest tests/ -v and report exact results.\"",
            styles["Callout"],
        )
    )

    return build_doc("02_AI_Developer_Handover_Guide.pdf", "AI Developer Handover Guide", s)


# ---------------------------------------------------------------------------
# PDF 3: BUYER USER MANUAL (ENGLISH + ROMAN URDU)
# ---------------------------------------------------------------------------
def build_pdf_3(styles):
    s = []
    s.append(
        cover_banner(
            "Buyer User Manual",
            "Simple Step-by-Step Setup Guide for Clients (English & Roman Urdu). "
            "No coding knowledge required — get your Binance Square Auto-Posting Bot live in 3 minutes.",
            "DOCUMENT 03  |  CLIENT / BUYER MANUAL",
            styles,
        )
    )
    s.append(Spacer(1, 10))

    s += section("Step 1: Get Your Binance Square OpenAPI Key", styles)
    s.append(bullet("Log in to your account at <b>https://www.binance.com</b> (desktop browser recommended).", styles))
    s.append(bullet("Go to <b>Square -> Profile Icon -> Creator Center -> OpenAPI / API Management</b>.", styles))
    s.append(bullet("Click <b>Create API Key</b> and give it a label (for example: <b>SquareBot</b>).", styles))
    s.append(bullet("Copy the generated key immediately and keep it private.", styles))
    s.append(
        Paragraph(
            "<b>SECURITY WARNING:</b> Only enable <b>POSTING</b> permission. NEVER enable Spot Trading, Futures Trading, "
            "or Withdrawal permissions. This bot only needs posting access to publish charts and text on Binance Square.",
            styles["Callout"],
        )
    )

    s += section("Step 2: Start the Bot (Choose Your Package Type)", styles)
    s.append(Paragraph("Option A — Standalone .EXE Package (No Python Required)", styles["H2"]))
    s.append(bullet("1. Extract the received ZIP folder anywhere on your Windows PC.", styles))
    s.append(bullet("2. Open the <b>.env</b> file with Notepad and paste your <b>BINANCE_SQUARE_OPENAPI_KEY</b> (if not already pre-filled).", styles))
    s.append(bullet("3. Save the file (<b>Ctrl + S</b>).", styles))
    s.append(bullet("4. Double-click <b>START_BOT.bat</b> — the bot will automatically scan markets, generate charts, and post!", styles))

    s.append(Paragraph("Option B — Script ZIP Package (Requires Python 3.11+)", styles["H2"]))
    s.append(bullet("1. Extract the ZIP folder to your Desktop.", styles))
    s.append(bullet("2. Double-click <b>setup.bat</b> and enter your Binance Square API Key, Brand Name, Style, and Interval.", styles))
    s.append(bullet("3. Double-click <b>start_bot.bat</b> to run 24/7 auto-posting (or <b>run.bat</b> for 1 instant post).", styles))
    s.append(bullet("4. Double-click <b>check_stats.bat</b> anytime to view win-rate and recent post outcomes.", styles))

    s += section("Step 3: Customize Styles & Settings (.env File)", styles)
    s.append(
        make_table(
            ["Setting", "Values", "What It Controls"],
            [
                ["POST_INTERVAL_MINUTES", "15, 30, 60", "How often the bot posts (30 or 60 recommended)."],
                ["MIN_24H_QUOTE_VOLUME", "15000000", "Minimum 24h Futures USDT volume ($15M+)."],
                ["COOLDOWN_HOURS", "3, 4, 6", "Prevents repeating the same coin within N hours."],
                ["CHART_STYLE", "cryptonexus, ai_researcher, custom, custom_image, sada, mobile, tradingview", "Controls how generated chart images look."],
                ["POST_STYLE", "cryptonexus, ai_researcher, custom, technical, clean, sniper, auto", "Controls post copywriting style."],
                ["CHART_TIMEFRAME", "auto, 1h, 4h", "auto picks the cleanest timeframe automatically."],
                ["DRY_RUN", "false / true", "true = test mode (no live posts), false = live posting."],
            ],
            [48, 56, 72],
            styles,
        )
    )
    s.append(Paragraph("How to Use Your Own Custom Style or Image", styles["H2"]))
    s.append(bullet("<b>Custom Post Text:</b> Edit <b>custom_styles/post_styles.json</b> using placeholders like {cashtag}, {direction}, {entry_low}, {entry_high}, {tp1}, {tp2}, {tp3}, {sl}, and set <b>POST_STYLE=custom</b>.", styles))
    s.append(bullet("<b>Custom Chart Theme:</b> Edit colors, aspect ratio (1:1 or 16:9), and overlays in <b>custom_styles/chart_styles.json</b> and set <b>CHART_STYLE=custom</b>.", styles))
    s.append(bullet("<b>Custom Direct Image:</b> Place your .png/.jpg inside <b>custom_charts/</b> (e.g. default.png or BTCUSDT.png) and set <b>CHART_STYLE=custom_image</b>.", styles))

    s.append(PageBreak())
    s += section("Important Notice: Account Lock & License Policy", styles)
    s.append(
        Paragraph(
            "Each commercial <b>BinanceSquareBot.exe</b> build is cryptographically locked to <b>ONE authorized Binance Square account</b> "
            "(using a SHA-256 hash of your OpenAPI key). Sharing, copying, or reselling the build for another account will "
            "automatically fail with <b>Account lock mismatch</b>. If you ever rotate your Binance API key, contact the seller "
            "for an updated build or binding reset.",
            styles["Callout"],
        )
    )

    s += section("Quick Troubleshooting", styles)
    s.append(
        make_table(
            ["Issue", "Solution"],
            [
                ["Account lock mismatch", "Make sure .env contains the exact authorized Binance Square OpenAPI Key registered with the seller."],
                ["API Error 220003 / 220004", "Re-check that your Square OpenAPI Key is copied cleanly without extra spaces and has Posting permission."],
                ["API Error 220009", "Binance Square daily limit (100 posts/day) reached. Bot resumes automatically next UTC day."],
                ["License EXPIRED", "If your package uses a timed license key (1D/7D/30D), contact the seller to renew."],
                ["No posts during flat market", "If a coin shows NO_TRADE with poor risk/reward, the bot skips it to protect quality and tries again next cycle."],
            ],
            [52, 124],
            styles,
        )
    )

    s += section("Roman Urdu Quick Guide (Asaan Khulasa)", styles)
    s.append(bullet("<b>1. API Key Le Lein:</b> Binance.com -> Square -> Creator Center -> OpenAPI me ja kar sirf <b>Posting permission</b> wali key banayein (Trading ya Withdrawal kabhi ON na karein).", styles))
    s.append(bullet("<b>2. .env File Update Karein:</b> Folder me <b>.env</b> Notepad me khol kar <b>BINANCE_SQUARE_OPENAPI_KEY=</b> ke aage apni key paste karein aur <b>Ctrl + S</b> se save karein.", styles))
    s.append(bullet("<b>3. Bot Chalayein:</b> Standalone <b>.EXE</b> package me Python install karne ki zaroorat nahi — bas <b>START_BOT.bat</b> double-click karein aur window khuli rehne dein.", styles))
    s.append(bullet("<b>4. Apna Style Badlein:</b> .env me <b>CHART_STYLE</b> aur <b>POST_STYLE</b> ko <b>cryptonexus</b>, <b>ai_researcher</b>, ya <b>custom</b> set karke bot dobara start karein.", styles))
    s.append(bullet("<b>5. Account Lock Rule:</b> Ye bot sirf <b>1 Binance account</b> ke liye locked hai. Kisi doosre account par chalane ya resell karne par kaam nahi karega.", styles))

    return build_doc("03_Buyer_User_Manual.pdf", "Buyer User Manual", s)


def main():
    styles = make_styles()
    p1 = build_pdf_1(styles)
    p2 = build_pdf_2(styles)
    p3 = build_pdf_3(styles)
    for p in (p1, p2, p3):
        print(f"GENERATED: {p} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
