"""Business events planted in the synthetic data.

The assistant is evaluated on whether it can find these. Story 3 (Black Friday
2026 discount) lives in weeks.PROMOTIONS; the rest are applied here.
"""
from datetime import date

# Story 1: DuoZone Air Fryer coating defect. Returns triple from March 2026,
# most of the extra returns say the non-stick coating is peeling, then a fixed
# batch brings returns back down by June.
COATING_SKU = "NJ-AF-200"
COATING_REASON = "Non-stick coating peeling"
COATING_PEAK = (date(2026, 3, 2), date(2026, 4, 20))
COATING_RECOVERY = (date(2026, 4, 27), date(2026, 5, 25))
COATING_PEAK_FACTOR = 3.0
COATING_RECOVERY_FACTOR = 1.6
COATING_REASON_SHARE = 0.55  # share of returns citing the coating during the defect

# Story 2: Stratus Cordless sells out on Amazon US for six weeks; other channels
# keep selling.
STOCKOUT_SKU = "SK-CS-300"
STOCKOUT_CHANNEL = ("Amazon", "US")
STOCKOUT_WEEKS = (date(2026, 5, 4), date(2026, 6, 8))
STOCKOUT_SELL_THROUGH = 0.05  # share of demand that could still be served

# Story 4: the German DTC site (launched 2 March 2026) ramps from 2% to its
# full share over 30 weeks.
DTC_RAMP_WEEKS = 30
DTC_START_SHARE = 0.02


def in_range(week: date, span: tuple[date, date]) -> bool:
    return span[0] <= week <= span[1]


def coating_factor(sku: str, week: date) -> float:
    if sku != COATING_SKU:
        return 1.0
    if in_range(week, COATING_PEAK):
        return COATING_PEAK_FACTOR
    if in_range(week, COATING_RECOVERY):
        return COATING_RECOVERY_FACTOR
    return 1.0


def is_stockout(sku: str, channel: str, region: str, week: date) -> bool:
    return sku == STOCKOUT_SKU and (channel, region) == STOCKOUT_CHANNEL and in_range(week, STOCKOUT_WEEKS)


def dtc_ramp_share(full_share: float, weeks_since_launch: int) -> float:
    progress = min(1.0, max(0, weeks_since_launch) / DTC_RAMP_WEEKS)
    return DTC_START_SHARE + (full_share - DTC_START_SHARE) * progress
