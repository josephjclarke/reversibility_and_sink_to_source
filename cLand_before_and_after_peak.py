import pandas as pd
import seaborn as sns
import tqdm
import wiemip_registry as wr
from constants import (
    MODEL_ORDER,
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
    return pd.concat(df)


def load_historical_carbon_model(model: str) -> pd.DataFrame:
    return (
        wr.land_carbon_stock(
            experiment="overshoot",
            model=model,
            forcing="stable",
            simulation="hist",
        )
        .resample("YE")
        .mean()
        .to_frame()
        .query("time < 2024")
        .assign(model=model)
    )


def load_global_carbon() -> (pd.DataFrame, pd.DataFrame):
    df = []
    df_hist = []
    for model in tqdm.tqdm(wr.models, desc=f"Loading Global Land Carbon"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"    Skipping {model} as it is not global")
            continue
        try:
            data = load_land_carbon_model(model)
            df.append(data)
            df_hist.append(load_historical_carbon_model(model))
            tqdm.tqdm.write("    Success :)")
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue
    return pd.concat(df).reset_index(), pd.concat(df_hist).reset_index()


if __name__ == "__main__":
    df, df_hist = load_global_carbon()
    df["year"] = df.time.dt.year
    df["peak_year"] = df.scenario.map(year_of_peak)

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
                        - g.loc[g["year"] == 2024, "land_carbon_PgC"].iloc[0]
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

    g = sns.lmplot(
        data=carbon.rename(columns={"model": "Model"}),
        x="change_before_peak",
        y="change_after_peak",
        hue="Model",
    )
    g.set_axis_labels(
        "Carbon gained between 2024 and peak year (PgC)",
        "Carbon Lost After the Peak Year (PgC)",
    )
    g.savefig("figures/gained_lost_carbon.pdf")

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
    g = sns.relplot(
        plot_df,
        x="gain_centered_by_vl",
        y="loss_centered_by_vl",
        hue="Model",
        hue_order=MODEL_ORDER,
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER,
    )
    sns.regplot(
        data=plot_df,
        x="gain_centered_by_vl",
        y="loss_centered_by_vl",
        scatter=False,
        ax=g.ax,
        color="black",
    )
    g.set_axis_labels(
        "Carbon gained before peak year relative to VL scenario (PgC)",
        "Carbon Lost After the Peak Year relative to VL scenario (PgC)",
    )
    g.savefig("figures/gained_lost_carbon_relative_to_VL.pdf")

    ###
    carbon["loss_mean_centered"] = carbon["change_after_peak"] - carbon.groupby(
        "model"
    )["change_after_peak"].transform("mean")
    carbon["gain_mean_centered"] = carbon["change_before_peak"] - carbon.groupby(
        "model"
    )["change_before_peak"].transform("mean")

    plot_df = carbon.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    g = sns.relplot(
        plot_df,
        x="gain_mean_centered",
        y="loss_mean_centered",
        hue="Model",
        hue_order=MODEL_ORDER,
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER,
    )
    g.set_axis_labels(
        "Carbon gained before peak year centered (PgC)",
        "Carbon Lost After the Peak Year centered (PgC)",
    )
    g.savefig("figures/gained_lost_carbon_relative_to_mean.pdf")