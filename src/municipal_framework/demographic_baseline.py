"""Shared components extracted from demographic baseline."""

from municipal_framework.cz.demographic_sources import (
    AGES,
    total,
)


def allocate_integer(margin, weights):
    """Allocate a known integer total using the largest-remainder rule."""
    if margin is None or not weights or total(weights.values()) in (None, 0):
        raise ValueError("An estimate needs a known margin and complete positive-mass weights")
    weight_sum = sum(weights.values())
    quotients = {age: divmod(margin * weight, weight_sum) for age, weight in weights.items()}
    ranked = sorted(quotients, key=lambda age: (-quotients[age][1], age))
    remainder = margin - sum(q for q, _ in quotients.values())
    increment = set(ranked[:remainder])
    return {age: q + (age in increment) for age, (q, _) in quotients.items()}


def shifted_weights(census, regional):
    # Approximate shares with four and five birthdays between March 2021 and December 2025.
    # For post-census birth cohorts use the ORP age shape, scaled to the town's census child mass.
    weights = dict.fromkeys(AGES, 0)
    if any(census.get(age) is None or regional.get(age) is None for age in AGES):
        raise ValueError("Missing age for cohort-shape estimate")
    # Match the ORP seed to the scale of the town near the point where shifted data starts.
    town_anchor = sum(census[age] for age in range(10))
    orp_anchor = sum(regional[age] for age in range(5, 15))
    if orp_anchor == 0:
        raise ValueError("No ORP anchor for post-census birth cohorts")
    for age in range(4):
        weights[age] = 100 * town_anchor * regional[age]
    weights[4] = 77 * town_anchor * regional[4]
    for age in AGES:
        weights[min(100, age + 4)] += 23 * orp_anchor * census[age]
        weights[min(100, age + 5)] += 77 * orp_anchor * census[age]
    return weights
