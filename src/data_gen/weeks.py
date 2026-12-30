"""Weeks, promotions and seasonality for the synthetic warehouse."""
from dataclasses import dataclass
from datetime import date, timedelta

from .catalog import FIRST_WEEK, WEEK_COUNT

ALL = "All"


def week_starts() -> list[date]:
    """Mondays covered by the data, oldest first."""
    return [FIRST_WEEK + timedelta(weeks=i) for i in range(WEEK_COUNT)]


@dataclass(frozen=True)
class Promotion:
    promo_id: str
    name: str
    week_start: date  # promotions last one week, Monday to Sunday
    region: str  # a region code or ALL
    channel: str  # a channel name or ALL
    brand: str  # a brand or ALL
    category: str  # a category or ALL
    discount_pct: float

    def applies_to(self, week: date, region: str, channel: str, brand: str, category: str) -> bool:
        return (
            self.week_start == week
            and self.region in (ALL, region)
            and self.channel in (ALL, channel)
            and self.brand in (ALL, brand)
            and self.category in (ALL, category)
        )


PROMOTIONS: tuple[Promotion, ...] = (
    Promotion("P2501", "Spring Sale 2025", date(2025, 3, 24), ALL, ALL, ALL, ALL, 0.15),
    Promotion("P2502", "Mother's Day Beauty 2025", date(2025, 5, 5), "US", ALL, "Sharkie", "Beauty", 0.20),
    Promotion("P2503", "Prime Day 2025", date(2025, 7, 7), ALL, "Amazon", ALL, ALL, 0.25),
    Promotion("P2504", "Black Friday 2025", date(2025, 11, 24), ALL, ALL, ALL, ALL, 0.25),
    Promotion("P2505", "Cyber Week 2025", date(2025, 12, 1), ALL, ALL, ALL, ALL, 0.15),
    Promotion("P2506", "Boxing Day 2025", date(2025, 12, 22), "UK", ALL, ALL, ALL, 0.20),
    Promotion("P2601", "Spring Sale 2026", date(2026, 3, 23), ALL, ALL, ALL, ALL, 0.15),
    Promotion("P2602", "Mother's Day Beauty 2026", date(2026, 5, 4), "US", ALL, "Sharkie", "Beauty", 0.20),
    Promotion("P2603", "Prime Day 2026", date(2026, 7, 13), ALL, "Amazon", ALL, ALL, 0.25),
    # Story 3: Ninjas went deeper on Black Friday 2026 than in 2025.
    Promotion("P2604", "Black Friday 2026 (Sharkie)", date(2026, 11, 23), ALL, ALL, "Sharkie", ALL, 0.25),
    Promotion("P2605", "Black Friday 2026 (Ninjas)", date(2026, 11, 23), ALL, ALL, "Ninjas", ALL, 0.35),
    Promotion("P2606", "Cyber Week 2026", date(2026, 11, 30), ALL, ALL, ALL, ALL, 0.15),
    Promotion("P2607", "Boxing Day 2026", date(2026, 12, 21), "UK", ALL, ALL, ALL, 0.20),
)

PROMO_LIFT_PER_DISCOUNT = 4.0  # a 25% discount gives 2x units

SUMMER_SUBCATEGORIES = {"Outdoor Grill", "Fan", "Frozen Drinks"}


def promotion_discount(week: date, region: str, channel: str, brand: str, category: str) -> float:
    """Deepest promotion that applies, or 0."""
    discounts = [p.discount_pct for p in PROMOTIONS if p.applies_to(week, region, channel, brand, category)]
    return max(discounts, default=0.0)


def seasonality(week: date, category: str, subcategory: str) -> float:
    """Demand multiplier for the week, before promotions."""
    month = week.month
    factor = {1: 0.75, 2: 0.85, 11: 1.25, 12: 1.45}.get(month, 1.0)
    if month == 12 and week.day >= 22:
        factor = 0.9  # the week after shipping cut-offs
    if subcategory in SUMMER_SUBCATEGORIES:
        factor *= 1.6 if month in (6, 7, 8) else 0.7 if month in (11, 12, 1, 2) else 1.0
    if category == "Beauty" and month == 12:
        factor *= 1.25  # gifting
    return factor
