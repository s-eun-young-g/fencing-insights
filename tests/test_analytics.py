"""Analytics tests on a small synthetic bout set with hand-computed expectations."""

from datetime import date

from fencestats.analytics import run_one, to_dataframe
from fencestats.models import Bout


def _bout(**kw) -> Bout:
    base = dict(
        fencer_id="1", opponent_id=None, opponent_name="X", opponent_club=None,
        opponent_country="USA", won=True, touches_for=5, touches_against=0,
        round_type="POOL", de_table=None, opponent_seed=None, opponent_rating=None,
        win_chance=None, tournament="T", event_name="Foil", weapon="foil",
        date=date(2025, 1, 1), event_seed=None, event_place=None, field_size=None,
    )
    base.update(kw)
    return Bout(**base)


def test_head_to_head_counts():
    bouts = [
        _bout(opponent_name="Alice", won=True, touches_for=5, touches_against=3),
        _bout(opponent_name="Alice", won=False, touches_for=2, touches_against=5),
        _bout(opponent_name="Alice", won=True, touches_for=5, touches_against=4),
        _bout(opponent_name="Bob", won=True),
    ]
    df = to_dataframe(bouts)
    res = run_one("h2h", df)
    assert "Alice" in res.headline  # most-fenced
    alice = next(r for r in res.rows if r[0] == "Alice")
    assert alice[1] == 3 and alice[2] == "2-1"      # bouts, W-L
    assert alice[4] == "+0"                          # touch diff (5-3)+(2-5)+(5-4)=0


def test_clutch_one_touch_only():
    bouts = [
        _bout(won=True, touches_for=5, touches_against=4),    # one-touch win
        _bout(won=False, touches_for=4, touches_against=5),   # one-touch loss
        _bout(won=True, touches_for=5, touches_against=0),    # blowout, not clutch
    ]
    df = to_dataframe(bouts)
    res = run_one("clutch", df)
    allrow = next(r for r in res.rows if r[0] == "All one-touch")
    assert allrow[1] == 2 and allrow[2] == "1-1"


def test_seed_above_below():
    # event A: seed 5 -> placed 2 (above by 3); event B: seed 1 -> placed 4 (below)
    bouts = [
        _bout(tournament="A", date=date(2025, 1, 1), event_seed=5, event_place=2),
        _bout(tournament="B", date=date(2025, 2, 1), event_seed=1, event_place=4),
    ]
    df = to_dataframe(bouts)
    res = run_one("seeding", df)
    above = next(r for r in res.rows if r[0] == "Above seed")
    below = next(r for r in res.rows if r[0] == "Below seed")
    assert above[1] == 1 and below[1] == 1


def test_de_upsets_both_directions():
    bouts = [
        # favorite (my seed 1 < opp 8) but lost -> upset suffered
        _bout(round_type="DE", de_table=8, won=False, event_seed=1, opponent_seed=8),
        # underdog (my seed 8 > opp 1) and won -> giant-kill
        _bout(round_type="DE", de_table=8, won=True, event_seed=8, opponent_seed=1),
        # favorite and won -> neither
        _bout(round_type="DE", de_table=8, won=True, event_seed=2, opponent_seed=5),
    ]
    df = to_dataframe(bouts)
    res = run_one("upsets", df)
    upset = next(r for r in res.rows if r[0].startswith("Upset"))
    gk = next(r for r in res.rows if r[0].startswith("Giant"))
    assert upset[1] == 1 and upset[2] == 2          # 1 upset out of 2 favored bouts
    assert gk[1] == 1 and gk[2] == 1                # 1 giant-kill out of 1 underdog bout


def test_streaks():
    seq = [True, True, True, False, False, True]  # chronological
    bouts = [
        _bout(won=w, date=date(2025, 1, i + 1)) for i, w in enumerate(seq)
    ]
    df = to_dataframe(bouts)
    res = run_one("streaks", df)
    vals = {r[0]: r[1] for r in res.rows}
    assert vals["Longest win streak"] == "3"
    assert vals["Longest losing streak"] == "2"
    assert vals["Current streak"] == "1 win"


def test_expectation_overperformance():
    bouts = [
        _bout(won=True, win_chance=0.2),
        _bout(won=True, win_chance=0.3),
        _bout(won=False, win_chance=0.9),
    ]
    df = to_dataframe(bouts)
    res = run_one("expectation", df)
    # actual 2 wins vs expected 1.4 -> overperforming
    assert "overperforming" in res.headline
