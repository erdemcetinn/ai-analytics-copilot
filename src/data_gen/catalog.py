"""Fictional consumer-appliance company used for the synthetic warehouse.

Two brands, Sharkie (floor care, beauty, home environment) and Ninjas (kitchen),
sold through retailers and a direct-to-consumer site in the US, UK and Germany.
All names and numbers are invented.
"""
from dataclasses import dataclass
from datetime import date

FIRST_WEEK = date(2025, 1, 6)  # Monday of ISO week 2025-W02
WEEK_COUNT = 104  # two years of weekly data
DE_DTC_LAUNCH = date(2026, 3, 2)


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    brand: str
    category: str
    subcategory: str
    launch_date: date
    list_price: float  # USD
    unit_cost: float  # USD, landed cost
    base_weekly_units: int  # US Amazon weekly units at steady state, before seasonality


def _p(sku, name, brand, category, subcategory, launch, price, cost_share, units):
    return Product(sku, name, brand, category, subcategory, launch, price, round(price * cost_share, 2), units)


OLD = date(2023, 1, 2)  # launched before the data starts

PRODUCTS: tuple[Product, ...] = (
    # Sharkie: floor care
    _p("SK-UP-100", "Navi-Glide Upright", "Sharkie", "Floor Care", "Upright Vacuum", OLD, 199.99, 0.42, 900),
    _p("SK-UP-110", "Navi-Glide Lift-Off", "Sharkie", "Floor Care", "Upright Vacuum", OLD, 249.99, 0.41, 700),
    _p("SK-UP-200", "Rotara Pet Upright", "Sharkie", "Floor Care", "Upright Vacuum", OLD, 299.99, 0.40, 520),
    _p("SK-UP-210", "Rotara Lift-Off Pro", "Sharkie", "Floor Care", "Upright Vacuum", OLD, 349.99, 0.39, 380),
    _p("SK-CS-300", "Stratus Cordless", "Sharkie", "Floor Care", "Cordless Stick", OLD, 329.99, 0.40, 820),
    _p("SK-CS-310", "Stratus Cordless Pet", "Sharkie", "Floor Care", "Cordless Stick", OLD, 379.99, 0.39, 560),
    _p("SK-CS-400", "AirWand Cordless", "Sharkie", "Floor Care", "Cordless Stick", OLD, 279.99, 0.43, 640),
    _p("SK-CS-410", "AirWand Cordless Pro", "Sharkie", "Floor Care", "Cordless Stick", date(2026, 4, 6), 429.99, 0.38, 450),
    _p("SK-RB-500", "SmartSense Robot", "Sharkie", "Floor Care", "Robot Vacuum", OLD, 299.99, 0.44, 600),
    _p("SK-RB-510", "SmartSense Robot Self-Empty", "Sharkie", "Floor Care", "Robot Vacuum", OLD, 449.99, 0.42, 420),
    _p("SK-RB-520", "SmartSense Robot Mop Pro", "Sharkie", "Floor Care", "Robot Vacuum", date(2025, 9, 1), 599.99, 0.41, 300),
    _p("SK-RB-600", "AutoMatrix Robot", "Sharkie", "Floor Care", "Robot Vacuum", OLD, 699.99, 0.40, 160),
    _p("SK-HH-700", "PocketVac Handheld", "Sharkie", "Floor Care", "Handheld Vacuum", OLD, 79.99, 0.45, 1100),
    _p("SK-CC-800", "StainStrike Carpet Cleaner", "Sharkie", "Floor Care", "Carpet Cleaner", OLD, 129.99, 0.44, 500),
    _p("SK-WD-900", "AquaGlide Wet & Dry", "Sharkie", "Floor Care", "Wet & Dry", OLD, 349.99, 0.42, 260),
    # Sharkie: beauty
    _p("SK-BT-100", "FlexiStyle Air Styler", "Sharkie", "Beauty", "Hair Styler", OLD, 279.99, 0.36, 650),
    _p("SK-BT-110", "FlexiStyle Air Styler Pro", "Sharkie", "Beauty", "Hair Styler", date(2025, 10, 6), 349.99, 0.35, 380),
    _p("SK-BT-200", "Glossa Hair Dryer", "Sharkie", "Beauty", "Hair Dryer", OLD, 199.99, 0.38, 520),
    _p("SK-BT-300", "SmoothWave Straightener", "Sharkie", "Beauty", "Straightener", OLD, 129.99, 0.40, 300),
    # Sharkie: home environment
    _p("SK-HE-100", "ClearAir Purifier", "Sharkie", "Home Environment", "Air Purifier", OLD, 249.99, 0.43, 340),
    _p("SK-HE-110", "ClearAir Purifier Max", "Sharkie", "Home Environment", "Air Purifier", OLD, 449.99, 0.41, 160),
    _p("SK-HE-200", "BreezeCore Fan", "Sharkie", "Home Environment", "Fan", date(2025, 5, 5), 179.99, 0.44, 300),
    # Ninjas: cooking
    _p("NJ-AF-100", "Crispo Glass Air Fryer", "Ninjas", "Cooking", "Air Fryer", OLD, 179.99, 0.44, 700),
    _p("NJ-AF-200", "DuoZone Air Fryer", "Ninjas", "Cooking", "Air Fryer", OLD, 199.99, 0.43, 1400),
    _p("NJ-AF-210", "DuoZone Air Fryer XL", "Ninjas", "Cooking", "Air Fryer", OLD, 249.99, 0.42, 800),
    _p("NJ-AF-300", "Snapper Compact Air Fryer", "Ninjas", "Cooking", "Air Fryer", OLD, 89.99, 0.47, 1200),
    _p("NJ-MC-100", "Foodo Pressure Cooker", "Ninjas", "Cooking", "Multicooker", OLD, 229.99, 0.44, 480),
    _p("NJ-MC-200", "Swifti Rapid Cooker", "Ninjas", "Cooking", "Multicooker", OLD, 179.99, 0.45, 420),
    _p("NJ-GR-100", "Emberwood Outdoor Grill", "Ninjas", "Cooking", "Outdoor Grill", OLD, 369.99, 0.43, 260),
    _p("NJ-GR-110", "Emberwood Pizza Oven", "Ninjas", "Cooking", "Outdoor Grill", OLD, 399.99, 0.42, 180),
    _p("NJ-OV-100", "FlipTop Countertop Oven", "Ninjas", "Cooking", "Countertop Oven", OLD, 229.99, 0.44, 380),
    _p("NJ-GR-200", "SearPro Indoor Grill", "Ninjas", "Cooking", "Indoor Grill", OLD, 199.99, 0.45, 340),
    # Ninjas: beverage
    _p("NJ-CF-100", "Lux Barista Espresso", "Ninjas", "Beverage", "Espresso Machine", OLD, 499.99, 0.42, 300),
    _p("NJ-CF-110", "Lux Barista Pro", "Ninjas", "Beverage", "Espresso Machine", date(2026, 2, 2), 699.99, 0.40, 160),
    _p("NJ-CF-200", "BrewMaster Drip Coffee", "Ninjas", "Beverage", "Drip Coffee", OLD, 149.99, 0.46, 520),
    _p("NJ-SL-100", "SlushiStar Frozen Drink Maker", "Ninjas", "Beverage", "Frozen Drinks", date(2025, 4, 7), 349.99, 0.43, 320),
    # Ninjas: food preparation
    _p("NJ-IC-100", "Creamy Ice Cream Maker", "Ninjas", "Food Preparation", "Ice Cream Maker", OLD, 199.99, 0.44, 900),
    _p("NJ-IC-110", "Creamy Deluxe", "Ninjas", "Food Preparation", "Ice Cream Maker", OLD, 249.99, 0.43, 520),
    _p("NJ-BL-100", "Pulsar Blender", "Ninjas", "Food Preparation", "Blender", OLD, 119.99, 0.45, 760),
    _p("NJ-BL-110", "Pulsar Blender Pro", "Ninjas", "Food Preparation", "Blender", OLD, 179.99, 0.44, 420),
    _p("NJ-BL-200", "BlendGo Portable Blender", "Ninjas", "Food Preparation", "Portable Blender", OLD, 59.99, 0.48, 980),
)


@dataclass(frozen=True)
class Channel:
    channel: str
    region: str
    channel_type: str  # Marketplace, Retailer, Warehouse Club, DTC
    share: float  # share of region demand at steady state
    launch_date: date


CHANNELS: tuple[Channel, ...] = (
    Channel("Amazon", "US", "Marketplace", 0.38, OLD),
    Channel("Walmart", "US", "Retailer", 0.17, OLD),
    Channel("Target", "US", "Retailer", 0.12, OLD),
    Channel("Best Buy", "US", "Retailer", 0.09, OLD),
    Channel("Costco", "US", "Warehouse Club", 0.10, OLD),
    Channel("Direct (DTC)", "US", "DTC", 0.14, OLD),
    Channel("Amazon", "UK", "Marketplace", 0.42, OLD),
    Channel("Currys", "UK", "Retailer", 0.22, OLD),
    Channel("Argos", "UK", "Retailer", 0.20, OLD),
    Channel("Direct (DTC)", "UK", "DTC", 0.16, OLD),
    Channel("Amazon", "DE", "Marketplace", 0.55, OLD),
    Channel("MediaMarkt", "DE", "Retailer", 0.45, OLD),
    Channel("Direct (DTC)", "DE", "DTC", 0.18, DE_DTC_LAUNCH),
)

REGION_SIZE = {"US": 1.0, "UK": 0.32, "DE": 0.24}

# Typical return rate by category, before channel effects.
BASE_RETURN_RATE = {
    "Floor Care": 0.045,
    "Beauty": 0.05,
    "Home Environment": 0.04,
    "Cooking": 0.035,
    "Beverage": 0.05,
    "Food Preparation": 0.03,
}

CHANNEL_RETURN_FACTOR = {"Marketplace": 1.2, "Retailer": 0.9, "Warehouse Club": 1.5, "DTC": 1.1}

COMMON_REASONS = {
    "Did not meet expectations": 0.30,
    "Defective on arrival": 0.18,
    "Changed mind": 0.17,
    "Missing parts": 0.07,
}

CATEGORY_REASONS = {
    "Floor Care": {"Battery life too short": 0.12, "Loses suction": 0.10, "Too loud": 0.06},
    "Beauty": {"Overheats": 0.14, "Too heavy": 0.08, "Too loud": 0.06},
    "Home Environment": {"Too loud": 0.16, "Filter issues": 0.12},
    "Cooking": {"Non-stick coating peeling": 0.06, "Hard to clean": 0.12, "Too big for counter": 0.10},
    "Beverage": {"Leaking": 0.14, "Hard to clean": 0.10, "Too loud": 0.04},
    "Food Preparation": {"Too loud": 0.12, "Hard to clean": 0.10, "Lid does not lock": 0.06},
}
