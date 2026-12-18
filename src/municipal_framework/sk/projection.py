"""Conditional January stocks. No age interpolation or inferred historical flows."""

from decimal import ROUND_HALF_UP, Decimal, localcontext
from statistics import median

from municipal_framework.sk.demography import FLOWS

CONTRACT = "demography-projection/1.0.0"
METHOD = "annual-differences/1.0.0"
BOUNDARY = "assume_fixed_unverified"


def checked(value):
    if value < 0:
        raise ValueError("Negative population")
    return value


def display(value):
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))


def step(stock, births, deaths, in_migration, out_migration, correction=0):
    for count in (stock, births, deaths, in_migration, out_migration):
        checked(count)
    remaining = checked(stock + births + in_migration - deaths - out_migration)
    return checked(remaining + correction)


def fit(training):
    values = [Decimal(checked(v)) for v in training]
    if len(values) < 2:
        raise ValueError("Need at least one annual difference")
    differences = [b - a for a, b in zip(values, values[1:])]
    return dict(max=max(differences), median=median(differences), min=min(differences))


def validate(training, actuals, cutoff):
    """Fixed origin: only training enters either estimated parameter."""
    delta = fit(training)["median"]
    base = Decimal(training[-1])
    models = {"linear": lambda h: base + h * delta, "persistence": lambda h: base}
    if all(v > 0 for v in training):
        factor = (base / training[0]) ** (Decimal(1) / (len(training) - 1))
        models["relative"] = lambda h: base * factor**h
    rows, scores = [], {}
    for model, forecast in models.items():
        errors = []
        for h, actual in enumerate(actuals, 1):
            estimate = checked(forecast(h))
            error = estimate - checked(actual)
            errors.append(error)
            rows.append(
                dict(
                    model=model,
                    date=f"{cutoff + h}-01-01",
                    actual=actual,
                    estimate=float(estimate),
                    signed=float(error),
                    absolute=float(abs(error)),
                    relative=float(error / actual) if actual else None,
                    status="derived",
                )
            )
        n = len(errors)
        scores[model] = dict(
            n=n,
            mae=float(sum(map(abs, errors)) / n),
            rmse=float((sum(e * e for e in errors) / n).sqrt()),
        )
    if "relative" not in models:
        scores["relative"] = "unavailable"
    return dict(
        errors=rows,
        scores=scores,
        linear_change=float(delta),
        factor=float(factor) if "relative" in models else None,
    )


def calculate(stocks, config, end, flows=None):
    start, cut, opening = (config[k] for k in ("start", "cutoff", "opening"))
    if not start < cut < opening < end <= 9999:
        raise ValueError("Invalid training, holdout or horizon")
    with localcontext() as ctx:
        ctx.prec = 36
        ctx.rounding = ROUND_HALF_UP
        training = [stocks[y] for y in range(start, cut + 1)]
        holdout = [stocks[y] for y in range(cut + 1, opening + 1)]
        validation = validate(training, holdout, cut)
        changes = fit(training + holdout)
        annual = []
        base = stocks[opening]
        for name in config["changes"]:
            for year in range(opening, end + 1):
                value = checked(base + (year - opening) * changes[name])
                annual.append(
                    dict(
                        model=name,
                        date=f"{year}-01-01",
                        persons=display(value),
                        status="observed" if year == opening else "scenario",
                    )
                )
        components = []
        if flows is not None:
            for name in ("repeat_latest", "zero_net"):
                inputs = {k: flows[k] for k in FLOWS}
                if name == "zero_net":
                    inputs["out_migration"] = inputs["in_migration"]
                stock = base
                for year in range(opening, end):
                    close = step(stock, **inputs)
                    components.append(
                        dict(
                            model=name,
                            period=[f"{year}-01-01", f"{year + 1}-01-01"],
                            opening=stock,
                            closing=close,
                            **inputs,
                            correction=0,
                            status="hypothetical",
                        )
                    )
                    stock = close
        return dict(
            validation=validation,
            annual=annual,
            components=components,
            changes={k: float(v) for k, v in changes.items()},
            sensitivity=dict(
                per_extra_opening_person=1,
                per_extra_annual_person=end - opening,
                per_extra_annual_net_migrant=end - opening,
                per_extra_year=float(changes["median"]),
            ),
        )
