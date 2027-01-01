"""Notices that have fooled our readers before. Every new trap goes here, with the right answer
checked by hand against the original notice. Run before changing a reader:
    python3 -m pytest -q tests        (or: python3 tests/test_parsers.py)
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import rns_directors as rd
import rns_holdings as rh

def text(name):
    return (HERE / "fixtures" / f"{name}.txt").read_text(encoding="utf-8")

def near(a, b, tol=0.01):
    return abs(float(a) - b) <= tol * b

# Directors' deals: (fixture, action, total volume, total value in £ from the notice)
DIRECTORS = [
    ("dir_deliveroo_3lines", "sell", 9_400_000, 14_830_728),         # three numbered sales
    ("dir_imi_multiline", "sell", 20_000, 627_626),                  # both prices first, then both volumes
    ("dir_asa_total_column", "buy", 121_286, 181_951),               # price, volume, total columns
    ("dir_crism_pence_heading_numbered", "buy", 203_589, 13_989),    # "Price (pence)" heading, "1) Name"
    ("dir_everyman_pence_heading_date", "buy", 40_000, 22_000),      # "Price (pence)" heading and a date
]

def test_directors():
    for name, action, vol, value in DIRECTORS:
        r = rd.parse(text(name))
        assert r["action"] == action, (name, r["action"])
        assert r["volume"] == vol, (name, r["volume"])
        assert near(r["value_gbp"], value), (name, r["value_gbp"])

def test_same_owner_transfer_is_not_a_sale():
    assert rd.parse(text("dir_applied_nutrition_same_owner"))["action"] == "other"
    # "Sale at 16.5p 463,343 / Purchase at 16.5p 463,343": same person, same day, same price (2026-12-30)
    assert rd.parse(text("dir_ixico_sale_and_purchase"))["action"] == "other"

def test_foreign_currency_is_not_pounds():
    # Prices in Chinese yuan ("CNY 6.600"); was read as £1.3m (2026-12-30)
    assert rd.parse(text("dir_mingyang_cny"))["value_gbp"] == ""

# Stake notices: (fixture, pct_now, pct_before, reason)
HOLDINGS = [
    ("hol_marwyn_octopus_below3", "0", "3.920000", ""),              # "<3.000%" = fell below 3%: a cut
    ("hol_marwyn_octopus_passive", "3.387200", "", "passive"),       # % rose only because shares were cancelled
    ("hol_marwyn_manager_to_zero", "0.000000", "18.926380", ""),
    ("hol_corero_decimal_comma", "5.71", "6.13", ""),                # "5,71 %" was read as 5% (2026-12-31)
]

def test_holdings():
    for name, now, before, reason in HOLDINGS:
        _, _, _, _, n, b, why = rh.parse(text(name))
        assert (n, b, why) == (now, before, reason), (name, n, b, why)

if __name__ == "__main__":
    for fn in (test_directors, test_same_owner_transfer_is_not_a_sale, test_holdings):
        fn(); print("ok", fn.__name__)
