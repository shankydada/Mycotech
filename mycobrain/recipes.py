"""Stage-wise crop recipes.

Each stage: (name, days, T_lo, T_hi, RH_lo, RH_hi, CO2_max, light_hours, gas)
gas is the CO2 output of the crop relative to a fruiting mushroom room.
Negative gas means a green plant that takes CO2 up while its lights are on.

These are starting bands from general grower guidance. Confirm them with the
spawn supplier for the exact strain before using them on a real crop.
"""

RECIPES = {
    "oyster": [
        ("Spawn run", 16, 22, 28, 70, 85, 5000, 0, 1.3),
        ("Pinning", 4, 18, 24, 88, 95, 1000, 12, 1.0),
        ("Fruiting", 6, 20, 26, 85, 93, 1000, 12, 1.0),
    ],
    "milky": [
        ("Spawn run", 18, 27, 34, 72, 86, 5000, 0, 1.3),
        ("Casing", 10, 28, 34, 80, 90, 3000, 0, 1.1),
        ("Fruiting", 10, 28, 34, 80, 90, 1000, 12, 1.0),
    ],
    "button": [
        ("Spawn run", 14, 22, 25, 84, 93, 5000, 0, 1.3),
        ("Pinning", 7, 12, 16, 85, 93, 1000, 0, 0.8),
        ("Cropping", 10, 14, 18, 80, 90, 1000, 0, 1.0),
    ],
}

# Published oyster guidance puts the CO2 limit for forming and growing caps at 800 ppm.
# The first exam used 1000; everything trained or examined on real weather uses this one.
STRICT = {**RECIPES, "oyster": [s if s[6] > 1000 else (*s[:6], 800, *s[7:]) for s in RECIPES["oyster"]]}

# Never shown to the network during training. Used only for the transfer test.
UNSEEN = {
    "saffron": [("Flowering", 14, 15, 18, 72, 85, 1200, 8, -0.1)],
    "lettuce": [("Growing", 21, 18, 24, 52, 70, 1200, 16, -0.6)],
    "microgreens": [("Growing", 9, 20, 25, 50, 66, 1200, 14, -0.4)],
}

# Months (0 = January) in which a room WITHOUT a heater can physically hold the crop.
SEASON = {
    "oyster": list(range(12)),
    "milky": [3, 4, 5, 6, 7, 8, 9],
    "button": [10, 11, 0, 1],
    "saffron": [9, 10, 11, 0],
    "lettuce": list(range(12)),
    "microgreens": list(range(12)),
}
