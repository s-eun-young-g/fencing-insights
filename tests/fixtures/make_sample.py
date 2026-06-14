"""Generate a synthetic fencingtracker-style history page for tests.

The committed ``history_sample.html`` contains **no real fencers** — every name,
club, and id here is invented. The markup faithfully mirrors a real fencingtracker
``/history`` page (verified by reverse-engineering live pages) so the parser tests
are still meaningful. Re-generate with:

    python tests/fixtures/make_sample.py
"""

from __future__ import annotations

from pathlib import Path

SUBJECT = "Alex Rivera (Lefty)"

# Each event: header fields + list of bout rows.
# row = (round, result, score, opp_display, opp_id, opp_slug, opp_seed, opp_rating,
#        opp_club, win_chance)
EVENTS = [
    {
        "tournament": "Cascadia Open 2025",
        "event": "Senior Mixed Foil",
        "event_id": 1001, "category": "E1, SNR", "date": "May 10, 2025",
        "place": "Place 3 of 12", "seed": "Seed 5", "rating": "Rating E25",
        "rows": [
            ("Pool", "Victory", "5:4", "CARTER Sam", 900000001, "Sam-Carter", 8, "E25", "Northgate FC", 60),
            ("Pool", "Victory", "5:2", "DOYLE Pat", 900000002, "Pat-Doyle", 6, "D24", "Sound Fencing", 70),
            ("Pool", "Defeat", "3:5", "EVANS Lee", 900000003, "Lee-Evans", 2, "B25", "Cascade Blades", 35),
            ("T8", "Victory", "15:9", "FORD Robin", 900000004, "Robin-Ford", 12, "E24", "Olympia FC", 55),
            ("T4", "Defeat", "14:15", "GRAY Alex", 900000005, "Alex-Gray", 1, "A25", "Cascade Blades", 20),
        ],
    },
    {
        "tournament": "Autumn Cup 2024",
        "event": "Junior Mens Foil",
        "event_id": 1002, "category": "E1, JNR", "date": "November 2, 2024",
        "place": "Place 1 of 8", "seed": "Seed 1", "rating": "Rating E24",
        "rows": [
            ("Pool", "Victory", "5:0", "HALL Jo", 900000006, "Jo-Hall", 7, "U", "Northgate FC", 85),
            ("Pool", "Victory", "5:3", "IRWIN Max", 900000007, "Max-Irwin", 4, "D25", "Sound Fencing", 72),
            ("T4", "Victory", "15:7", "KANG Sky", 900000008, "Sky-Kang", 5, "E25", "Olympia FC", 78),
            ("T2", "Victory", "15:14", "LOPEZ Ari", 900000009, "Ari-Lopez", 3, "C25", "Cascade Blades", 52),
        ],
    },
    {
        "tournament": "Winter Regional 2024",
        "event": "Senior Mixed Foil",
        "event_id": 1003, "category": "E1, SNR", "date": "January 20, 2024",
        "place": "Place 5 of 10", "seed": "Seed 2", "rating": "Rating D24",
        "rows": [
            ("Pool", "Defeat", "4:5", "MOORE Sky", 900000010, "Sky-Moore", 9, "E25", "Sound Fencing", 48),
            ("Pool", "Victory", "5:4", "NASH Lou", 900000011, "Lou-Nash", 6, "D24", "Northgate FC", 58),
            ("T8", "Defeat", "12:15", "OWENS Ray", 900000012, "Ray-Owens", 7, "D25", "Cascade Blades", 63),
        ],
    },
]


def _result_letter(result: str) -> str:
    return {"Victory": "V", "Defeat": "D"}[result]


def _row_html(r) -> str:
    rnd, result, score, name, oid, slug, seed, rating, club, chance = r
    bout_label = "Pool" if rnd == "Pool" else rnd
    search = f"{name} {slug.replace('-', ' ')} {club} USA {rating} {oid}"
    return f"""
                <tr data-ranking-search="{search}">
                    <td class="person-history__bout-col" data-ranking-text="{bout_label}"><div><span class="text-nowrap">{bout_label}</span></div></td>
                    <td class="person-history__result-col" data-ranking-text="{result}"><span class="square">{_result_letter(result)}</span></td>
                    <td class="person-history__score-col" data-ranking-text="{score}">{score}</td>
                    <td data-ranking-text="{name}" class="person-history__opponent-cell person-history__opponent-col"><span><a href="/p/{oid}/{slug}/history">{name}</a></span></td>
                    <td data-ranking-text="USA" class="person-history__country-col"><span class="flag-icon flag-icon-us" title="USA"></span></td>
                    <td class="ranking-table__numeric person-history__seed-col" data-ranking-value="{seed}">{seed}</td>
                    <td class="ranking-table__numeric person-history__rank-col" data-ranking-value="">-</td>
                    <td class="person-history__rating-col" data-ranking-text="{rating}">{rating}</td>
                    <td class="ranking-table__numeric person-history__place-col" data-ranking-value="">-</td>
                    <td class="person-history__club-col" data-ranking-text="{club}">{club}</td>
                    <td class="ranking-table__numeric person-history__opp-strength-col" data-ranking-value="1500">1500</td>
                    <td class="ranking-table__numeric person-history__your-strength-col" data-ranking-value="1600">1600</td>
                    <td class="ranking-table__numeric person-history__change-col" data-ranking-value="5.0">5.0</td>
                    <td class="ranking-table__numeric person-history__chance-col" data-ranking-value="{chance}">{chance}%</td>
                </tr>"""


def _event_html(ev) -> str:
    rows = "".join(_row_html(r) for r in ev["rows"])
    search = " ".join(f"{r[3]} {r[5].replace('-', ' ')} {r[8]} {r[4]}" for r in ev["rows"])
    return f"""
    <section class="ranking-panel person-history__event-panel" data-person-history-bout-search="{search}">
        <div class="ranking-panel__header ranking-panel__header--with-tools">
            <div class="ranking-panel__title-group">
                <h2>{ev['tournament']}</h2>
                <div class="ranking-panel__meta person-history__event-meta">
                    <p class="person-history__event-kicker">
                        <span class="person-history__meta-chip person-history__meta-chip--event"><a class="club-section-link person-history__event-link" href="/event/{ev['event_id']}/results">{ev['event']}</a></span>
                        <span class="person-history__meta-chip">{ev['category']}</span>
                        <span class="person-history__meta-chip">{ev['date']}</span>
                    </p>
                </div>
                <p class="person-history__event-summary person-history__event-facts">
                    <span class="person-history__fact-chip">{ev['place']}</span>
                    <span class="person-history__fact-chip">{ev['seed']}</span>
                    <span class="person-history__fact-chip">{ev['rating']}</span>
                    <span class="person-history__fact-chip person-history__fact-chip--club">Riverside Fencing Academy</span>
                </p>
            </div>
        </div>
        <div class="table-responsive person-history__event-table-wrap">
            <table class="table table-striped table-hover ranking-table ranking-table--compact person-history__event-table mb-0" data-ranking-table>
                <thead><tr><th>Bout</th><th></th><th>Score</th><th>Opponent</th><th>Country</th><th>Seed</th><th>Rank</th><th>Rating</th><th>Place</th><th>Club</th><th>Opp Str</th><th>Str</th><th>Change</th><th>Win Chance</th></tr></thead>
                <tbody class="table-group-divider">{rows}
                </tbody>
            </table>
        </div>
    </section>"""


def build_html() -> str:
    events = "".join(_event_html(ev) for ev in EVENTS)
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8" /><title>Fencing Tracker</title></head>
<body>
    <h1>{SUBJECT}</h1>
    <div class="person-history">{events}
    </div>
</body>
</html>"""


if __name__ == "__main__":
    out = Path(__file__).parent / "history_sample.html"
    out.write_text(build_html(), encoding="utf-8")
    print(f"wrote {out}")
