"""Colors and hand-built pieces of the Home Field Advantage look: matchup card, podium, scoreboard."""
import random
from html import escape

GOLD, SILVER, BRONZE = "#FFC72C", "#C9D1D9", "#D08C4A"
MEDALS = [GOLD, SILVER, BRONZE]
INK = "#08251B"  # dark lettering on a medal color
WHITE, TURF = "#FFFFFF", "#6FBF8F"

CSS = f"""<style>
/* mowed-grass stripes behind the page */
.stApp {{ background-image: repeating-linear-gradient(90deg, transparent 0 110px,
          rgba(255, 255, 255, 0.045) 110px 220px); }}
[data-testid="stSidebar"] {{ border-right: 5px solid {GOLD}; }}

h1, h2, h3 {{ text-transform: uppercase; letter-spacing: 0.03em; font-style: italic; }}
/* page title as a stadium sign */
.stMain h1 {{ background: #03140E; border: 3px solid {GOLD}; border-radius: 12px; text-align: center;
              padding: 1rem 1rem 1.1rem; margin-bottom: 0.9rem; text-shadow: 3px 3px 0 #8A6A10;
              box-shadow: 0 0 0 3px #03140E, 0 0 0 5px {WHITE}; }}
/* jersey stripes under section headings: gold over white */
h2, h3 {{ background: linear-gradient({GOLD}, {GOLD}) left bottom 5px / 100% 5px no-repeat,
          linear-gradient({WHITE}, {WHITE}) left bottom / 100% 2px no-repeat; }}
.stMain h2, .stMain h3 {{ padding-bottom: 1rem; }}

/* slanted athletic buttons that light up gold */
.stButton button {{ transform: skewX(-8deg); border: 2px solid {GOLD}; background: #03140E;
                    transition: transform 0.15s, background 0.15s; }}
.stButton button > div {{ transform: skewX(8deg); }}
.stButton button p {{ font-family: Oswald, sans-serif; font-weight: 600; text-transform: uppercase;
                      letter-spacing: 0.06em; }}
.stButton button:enabled:hover {{ background: {GOLD}; color: {INK}; transform: skewX(-8deg) translateY(-2px); }}
.stButton button[kind="primary"] {{ background: {GOLD}; color: {INK}; }}

/* progress bars: thicker, with candy stripes like a stadium ribbon board */
[data-testid="stProgress"] [role="progressbar"] > div > div {{ height: 0.9rem; border-radius: 0.5rem; }}
[data-testid="stProgress"] [role="progressbar"] > div > div > div {{
  background-image: repeating-linear-gradient(-55deg, transparent 0 9px, rgba(255, 255, 255, 0.55) 9px 18px); }}

/* tables and charts sit on their own panels so the stripes do not run through them */
[data-testid="stMarkdownContainer"] table {{ background: #072A1F; }}
/* a wide table scrolls inside its own box instead of stretching the page on a phone */
[data-testid="stMarkdownContainer"]:has(> table) {{ overflow-x: auto; }}
[data-testid="stMarkdownContainer"] table th {{ font-family: Oswald, sans-serif; text-transform: uppercase;
                                              color: {GOLD}; }}
[data-testid="stVegaLiteChart"] {{ background: #0B3D2E; outline: 2px solid {GOLD}; outline-offset: 8px;
                                  border-radius: 4px; box-shadow: 0 0 0 8px #0B3D2E; }}

.podium {{ display: flex; align-items: flex-end; gap: 0.6rem; font-family: Oswald, sans-serif; }}
.step {{ flex: 1; min-width: 0; text-align: center; }}
.step .county {{ font-size: 1.15rem; font-weight: 600; line-height: 1.3; padding: 0 0.2rem 0.4rem; }}
.step .block {{ color: {INK}; border-radius: 8px 8px 0 0; padding-top: 0.7rem; }}
.step .place {{ font-size: 2.2rem; font-weight: 700; line-height: 1.1; }}
.step .fit {{ font-size: 1rem; font-weight: 600; }}
.place1 {{ order: 2; }} .place1 .block {{ background: {GOLD}; height: 9.5rem; }}
.place2 {{ order: 1; }} .place2 .block {{ background: {SILVER}; height: 7.5rem; }}
.place3 {{ order: 3; }} .place3 .block {{ background: {BRONZE}; height: 6rem; }}

.board {{ width: 100%; table-layout: fixed; border-collapse: collapse; background: #03140E;
          border: 4px solid {GOLD}; font-family: Oswald, sans-serif; text-align: center; }}
.board th, .board td {{ border: 1px solid #24503D; padding: 0.55rem 0.4rem; text-align: center;
                        vertical-align: middle; overflow-wrap: break-word; }}
.board .team {{ font-size: 1.3rem; font-weight: 700; text-transform: uppercase; }}
.board .middle {{ width: 24%; color: #A9CDBB; font-size: 0.9rem; font-weight: 600;
                  text-transform: uppercase; letter-spacing: 0.08em; }}
.board .total {{ font-size: 3.6rem; font-weight: 700; color: {GOLD}; line-height: 1.1;
                 font-variant-numeric: tabular-nums; }}
.board .score {{ font-size: 2rem; font-weight: 700; line-height: 1.2; }}
.board .raw {{ font-size: 0.95rem; font-weight: 500; }}
.board .win {{ background: {GOLD}; color: {INK}; }}
.board .win .total {{ color: {INK}; }}
.board .tag {{ font-size: 0.75rem; font-weight: 700; letter-spacing: 0.15em; }}
.board .final {{ color: {GOLD}; font-size: 1.15rem; font-weight: 700; text-transform: uppercase; }}

.matchup {{ display: flex; align-items: stretch; gap: 0.8rem; font-family: Oswald, sans-serif;
            text-align: center; animation: glide-in 0.45s ease-out; }}
.contender {{ flex: 1; min-width: 0; background: #03140E; border: 3px solid {GOLD}; border-radius: 12px;
              padding: 1.4rem 0.6rem; }}
.contender .icon {{ font-size: 2.8rem; line-height: 1.2; }}
.contender .factor {{ font-size: 1.9rem; font-weight: 700; text-transform: uppercase; line-height: 1.2; }}
.contender .better {{ color: #A9CDBB; font-size: 1rem; font-weight: 500; }}
.versus {{ align-self: center; flex: none; display: grid; place-items: center; width: 4.6rem; height: 4.6rem;
            border-radius: 50%; background: {GOLD}; color: {INK}; border: 4px solid {WHITE};
            font-size: 1.9rem; font-weight: 700; font-style: italic; }}
.question {{ text-align: center; font-family: Oswald, sans-serif; font-size: 1.4rem; font-weight: 500;
             line-height: 1.4; max-width: 46rem; margin: 1rem auto 0; animation: glide-in 0.45s ease-out; }}
@keyframes glide-in {{ from {{ opacity: 0; transform: translateX(60px); }}
                       to {{ opacity: 1; transform: translateX(0); }} }}

.st-key-picks button {{ min-height: 4.5rem; border: 2px solid {GOLD}; }}
.st-key-picks button p {{ font-family: Oswald, sans-serif; font-size: 1.35rem; font-weight: 600; }}
.st-key-picks button[kind="primary"] {{ color: {INK}; }}

.champion {{ text-align: center; font-family: Oswald, sans-serif; font-size: 1.8rem; font-weight: 700;
             text-transform: uppercase; color: {INK}; background: {GOLD}; border-radius: 10px;
             padding: 0.8rem; animation: pop-in 0.6s ease-out; }}
@keyframes pop-in {{ 0% {{ opacity: 0; transform: scale(0.6); }} 70% {{ transform: scale(1.05); }}
                     100% {{ opacity: 1; transform: scale(1); }} }}

[class*="st-key-screen_"] {{ animation: glide-in 0.45s ease-out; }}

/* confetti falls once over the whole window and never blocks a click */
.confetti {{ position: fixed; inset: 0; overflow: hidden; pointer-events: none; z-index: 999999; }}
.confetti i {{ position: absolute; top: -20px; opacity: 0; animation: fall linear forwards; }}
@keyframes fall {{ 0% {{ opacity: 1; transform: translate(0, 0) rotate(0deg) rotateX(0deg); }}
                   85% {{ opacity: 1; }}
                   100% {{ opacity: 0; transform: translate(var(--drift), 105vh) rotate(var(--spin)) rotateX(900deg); }} }}

@media (prefers-reduced-motion: reduce) {{
  .confetti {{ display: none; }}
  .matchup, .question, .champion, [class*="st-key-screen_"] {{ animation: none; }}
}}

@media (max-width: 640px) {{
  .contender .factor {{ font-size: 1.2rem; }}
  .versus {{ width: 2.8rem; height: 2.8rem; font-size: 1.1rem; border-width: 2px; }}
  .question {{ font-size: 1.15rem; }}
  .podium {{ flex-direction: column; align-items: stretch; }}
  .step {{ order: 0; }}
  .step .block {{ height: auto; padding-bottom: 0.7rem; border-radius: 0 0 8px 8px; }}
  .place2 {{ order: 1; }} .place1 {{ order: 0; }} .place3 {{ order: 2; }}
  .board .team {{ font-size: 1rem; }}
  .board .total {{ font-size: 2.4rem; }}
  .board .middle {{ font-size: 0.7rem; letter-spacing: 0; }}
}}
</style>"""


def podium(places):
    """places: (county name, fit score) for first, second and third."""
    steps = "".join(
        f'<div class="step place{place}"><div class="county">{escape(name)}</div>'
        f'<div class="block"><div class="place">{label}</div>'
        f'<div class="fit">Fit {fit:.1f}</div></div></div>'
        for place, (label, (name, fit)) in enumerate(zip(["1ST", "2ND", "3RD"], places), start=1))
    return f'<div class="podium">{steps}</div>'


def confetti(pieces=180):
    """Paper confetti in the theme colors, each piece with its own start, speed and spin."""
    pick = random.Random()
    bits = "".join(
        f'<i style="left:{pick.uniform(0, 100):.1f}%;width:{pick.randint(7, 12)}px;'
        f'height:{pick.randint(10, 18)}px;background:{pick.choice([GOLD, GOLD, WHITE, SILVER, BRONZE, TURF])};'
        f'animation-duration:{pick.uniform(2.6, 4.2):.2f}s;animation-delay:{pick.uniform(0, 1.2):.2f}s;'
        f'--drift:{pick.randint(-120, 120)}px;--spin:{pick.randint(-720, 720)}deg"></i>'
        for _ in range(pieces))
    return f'<div class="confetti" aria-hidden="true">{bits}</div>'


def matchup_card(number, left, right, question):
    """left and right: (icon, factor name, what counts as better). The number restarts the animation."""
    sides = [f'<div class="contender"><div class="icon">{icon}</div><div class="factor">{escape(name)}</div>'
             f'<div class="better">{escape(better)}</div></div>' for icon, name, better in (left, right)]
    return (f'<div class="matchup" data-matchup="{number}">{sides[0]}<div class="versus">VS</div>{sides[1]}</div>'
            f'<p class="question">{escape(question)}</p>')


def _side(content, won):
    tag = '<div class="tag">&#9733; WIN</div>' if won else ""
    return f'<td class="{"win" if won else ""}">{content}{tag}</td>'


def scoreboard(names, fits, fit_winner, rows):
    """rows: (factor, [two raw values], [two scores], winner), winner 0, 1 or None for a tie."""
    teams = [f'<th class="team" scope="col">{escape(n)}</th>' for n in names]
    totals = [_side(f'<div class="total">{f:.1f}</div>', fit_winner == i) for i, f in enumerate(fits)]
    body = [f'<tr>{teams[0]}<th class="middle">vs</th>{teams[1]}</tr>',
            f'<tr>{totals[0]}<th class="middle" scope="row">Fit score</th>{totals[1]}</tr>']
    for factor, values, scores, winner in rows:
        cells = [_side(f'<div class="score">{s:.0f}</div><div class="raw">{escape(v)}</div>', winner == i)
                 for i, (v, s) in enumerate(zip(values, scores))]
        tie = "<br>Tie" if winner is None else ""
        body.append(f'<tr>{cells[0]}<th class="middle" scope="row">{escape(factor)}{tie}</th>{cells[1]}</tr>')
    result = "Tie game" if fit_winner is None else f"{escape(names[fit_winner])} wins the matchup"
    body.append(f'<tr><td class="final" colspan="3">{result}</td></tr>')
    return f'<table class="board">{"".join(body)}</table>'
