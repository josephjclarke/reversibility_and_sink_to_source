import pandas as pd
import scipy.stats
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]

from constants import (
    OVERSHOOT_SCENARIO_ORDER,
    OVERSHOOT_SCENARIOS,
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
    year_of_peak,
)


def load_land_carbon_model(model: str) -> pd.DataFrame:
    df = []
    for scenario in OVERSHOOT_SCENARIOS:
        for pattern in PATTERNS:
            try:
                data = (
                    wr.land_carbon_stock(
                        experiment="overshoot",
                        model=model,
                        forcing=pattern,
                        simulation=scenario,
                    )
                    .resample("YE")
                    .mean()
                    .to_frame()
                    .query("time >= 2024 and time <= 2300")
                    .assign(model=model, scenario=scenario, pattern=pattern)
                )
                df.append(data)
            except (NotImplementedError, ValueError, FileNotFoundError):
                continue
    return pd.concat(df)


def load_global_carbon() -> pd.DataFrame:
    df = []
    for model in tqdm.tqdm(wr.models, desc="Loading Global Land Carbon"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"    Skipping {model} as it is not global")
            continue
        try:
            data = load_land_carbon_model(model)
            df.append(data)
            tqdm.tqdm.write("    Success :)")
        except (ValueError, wr.core.ProvisionalDataError):
            tqdm.tqdm.write("    Failure :(")
            continue
    return pd.concat(df).reset_index()


if __name__ == "__main__":
    df = load_global_carbon()
    df["year"] = df.time.dt.year
    df["peak_year"] = df.scenario.map(year_of_peak)
    baseline_year = df.groupby("model")["year"].transform("min")
    df["baseline_year"] = baseline_year

    if (baseline_year != 2024).any():
        print(
            "Something strange is going on: minimum year is not 2024 for some models."
        )
        print(
            df.loc[baseline_year != 2024, ["model", "year"]]
            .drop_duplicates()
            .sort_values(["model", "year"])
            .groupby("model")["year"]
            .min()
        )

    group_cols = ["model", "scenario", "pattern"]

    carbon = (
        df.sort_values("year")
        .groupby(group_cols)
        .apply(
            lambda g: pd.Series(
                {
                    "change_before_peak": (
                        g.loc[
                            g["year"] == g["peak_year"].iloc[0], "land_carbon_PgC"
                        ].iloc[0]
                        - g.loc[
                            g["year"] == g["baseline_year"], "land_carbon_PgC"
                        ].iloc[0]
                    ),
                    "change_after_peak": (
                        g.loc[
                            g["year"] == g["peak_year"].iloc[0], "land_carbon_PgC"
                        ].iloc[0]
                        - g["land_carbon_PgC"].iloc[-1]
                    ),
                }
            )
        )
        .reset_index()
    )

    sns.set_context("paper")

    g = sns.lmplot(
        data=carbon.rename(columns={"model": "Model"}),
        x="change_before_peak",
        y="change_after_peak",
        hue="Model",
        palette="tab20",
    )
    g.set_axis_labels(
        "Carbon gained between 2024 and peak year (PgC)",
        "Carbon Lost After the Peak Year (PgC)",
    )
    g.savefig("supplement/figures/gained_lost_carbon.pdf")

    ###
    baseline = (
        carbon.query("scenario == 'vl'")
        .groupby("model")[["change_after_peak", "change_before_peak"]]
        .mean()
    )

    carbon["loss_centered_by_vl"] = carbon["change_after_peak"] - carbon["model"].map(
        baseline["change_after_peak"]
    )
    carbon["gain_centered_by_vl"] = carbon["change_before_peak"] - carbon["model"].map(
        baseline["change_before_peak"]
    )

    plot_df = carbon.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    carbon["loss_mean_centered"] = carbon["change_after_peak"] - carbon.groupby(
        "model"
    )["change_after_peak"].transform("mean")
    carbon["gain_mean_centered"] = carbon["change_before_peak"] - carbon.groupby(
        "model"
    )["change_before_peak"].transform("mean")

    results = []
    for model, g in carbon.groupby("model"):
        res = scipy.stats.linregress(
            g["gain_mean_centered"],
            g["loss_mean_centered"],
        )

        results.append(
            {
                "model": model,
                "gradient": res.slope,
                "intercept": res.intercept,
                "R²": res.rvalue**2,
                "p-value": res.pvalue,
                "n": len(g),
            }
        )

    regression_df = pd.DataFrame(results)

    print()
    print("=" * 60)
    print("Fits for individual models")
    print(regression_df.to_string(index=False, float_format="{:.3f}".format))
    print("=" * 60)

    plot_df = carbon.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    x = plot_df["gain_mean_centered"]
    y = plot_df["loss_mean_centered"]
    res = scipy.stats.linregress(x, y)
    sign = "+" if res.intercept >= 0 else "-"

    print()
    print("=" * 60)
    print("Fit for all models")
    print(
        f"y = {res.slope:.3f}x {sign} {abs(res.intercept):.3f}  "
        f"(R² = {res.rvalue**2:.3f}, p = {res.pvalue:.3g})"
    )
    print("=" * 60)

    g = sns.relplot(
        plot_df,
        x="gain_mean_centered",
        y="loss_mean_centered",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        palette="tab20",
    )
    sns.regplot(
        data=plot_df,
        x="gain_mean_centered",
        y="loss_mean_centered",
        scatter=False,
        ax=g.ax,
        color="black",
    )
    g.set_axis_labels(
        "Pre-peak carbon gain anomaly (PgC)",
        "Post-peak carbon loss anomaly (PgC)",
    )
    g.savefig("supplement/figures/gained_lost_carbon_relative_to_mean.pdf")
