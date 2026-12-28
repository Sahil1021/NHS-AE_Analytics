"""Compare three forecasts of monthly 4-hour breaches, then forecast ahead."""
import matplotlib.pyplot as plt
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from settings import OUTPUT_FOLDER, get_engine

TEST_MONTHS = 6
FUTURE_MONTHS = 6


def read_breaches():
    """Return England's monthly breaches as a series in date order."""
    query = "SELECT month_start, breaches_all FROM v_national_month ORDER BY month_start"
    table = pd.read_sql(query, get_engine(), parse_dates=["month_start"])
    return table.set_index("month_start")["breaches_all"].astype(float).asfreq("MS")


def seasonal_naive(train, steps):
    """Forecast each month as the same month one year earlier."""
    dates = pd.date_range(train.index[-1], periods=steps + 1, freq="MS")[1:]
    values = [train[date - pd.DateOffset(years=1)] for date in dates]
    return pd.Series(values, index=dates)


def holt_winters(train, steps):
    """Forecast from a smoothed level, a fading trend and a yearly pattern."""
    model = ExponentialSmoothing(
        train, trend="add", damped_trend=True, seasonal="add", seasonal_periods=12
    )
    return model.fit().forecast(steps)


def sarima(train, steps):
    """Forecast from recent changes and changes since the same month last year."""
    model = SARIMAX(train, order=(0, 1, 1), seasonal_order=(0, 1, 1, 12))
    return model.fit(disp=False).forecast(steps)


MODELS = {
    "Seasonal naive": seasonal_naive,
    "Holt-Winters": holt_winters,
    "SARIMA": sarima,
}


def mape(actual, forecast):
    """Return the average size of the error as a percentage of the actual."""
    return ((actual - forecast).abs() / actual).mean() * 100


def compare_models(breaches):
    """Score every model on the last months, which it never sees in training."""
    train = breaches.iloc[:-TEST_MONTHS]
    test = breaches.iloc[-TEST_MONTHS:]

    forecasts = pd.DataFrame({"actual": test})
    scores = []
    for name, model in MODELS.items():
        forecasts[name] = model(train, TEST_MONTHS)
        scores.append({"model": name, "mape_percent": mape(test, forecasts[name])})

    return forecasts, pd.DataFrame(scores).sort_values("mape_percent", ignore_index=True)


def draw_chart(breaches, tested, future, best):
    """Save a chart of actual breaches, the test forecast and the next months."""
    figure, axis = plt.subplots(figsize=(10, 5))
    axis.plot(breaches.index, breaches / 1000, color="#257de0", linewidth=2, label="Actual")
    axis.plot(tested.index, tested / 1000, color="#f47230", linewidth=2,
              label=f"{best}, tested on unseen months")
    axis.plot(future.index, future / 1000, color="#f47230", linewidth=2, linestyle="--",
              label=f"{best}, next {FUTURE_MONTHS} months")

    axis.set_ylim(bottom=0)
    axis.set_ylabel("Breaches (thousands)", color="#666666")
    axis.set_title("Monthly 4-hour breaches in England, all A&E types",
                   loc="left", color="#191919", fontweight="bold")
    axis.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color("#c2c2c2")
    axis.tick_params(colors="#666666", length=0)
    axis.legend(frameon=False, loc="lower left", labelcolor="#666666")

    figure.savefig(OUTPUT_FOLDER / "forecast.png", dpi=150, bbox_inches="tight")
    plt.close(figure)


def make_output(breaches, forecasts, future, best):
    """Put actuals, test forecasts and future forecasts in one long table."""
    parts = [
        pd.DataFrame({"month_start": breaches.index, "series": "Actual",
                      "breaches": breaches.values}),
        pd.DataFrame({"month_start": future.index, "series": f"{best} (next months)",
                      "breaches": future.values}),
    ]
    for name in MODELS:
        parts.append(
            pd.DataFrame({"month_start": forecasts.index, "series": f"{name} (test)",
                          "breaches": forecasts[name].values})
        )
    output = pd.concat(parts, ignore_index=True)
    output["breaches"] = output["breaches"].round().astype(int)
    return output


def main():
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    breaches = read_breaches()

    forecasts, scores = compare_models(breaches)
    best = scores.loc[0, "model"]
    print(scores.round(2).to_string(index=False))
    print("Lowest error:", best)

    future = MODELS[best](breaches, FUTURE_MONTHS)
    output = make_output(breaches, forecasts, future, best)

    draw_chart(breaches, forecasts[best], future, best)
    output.to_csv(OUTPUT_FOLDER / "forecast.csv", index=False)
    scores.round(2).to_csv(OUTPUT_FOLDER / "forecast_scores.csv", index=False)

    with get_engine().begin() as connection:
        output.to_sql("forecast_breaches", connection, if_exists="replace", index=False)
        scores.to_sql("forecast_scores", connection, if_exists="replace", index=False)


if __name__ == "__main__":
    main()
