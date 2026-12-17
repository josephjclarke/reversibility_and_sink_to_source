import pandas as pd
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]
import xarray as xr

from compute_concentrations import PgCH4_to_MtCH4
from constants import (
    FONT_SCALE,
    FORCING_DIR,
    LAND_SINK_MEAN_PERIOD,
    MODEL_ORDER,
    OVERSHOOT_SCENARIOS,
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
)

METHANE_FLUX_COMPONENTS = ["wetCH4", "fch4soil", "fCH4Fire"]


def add_fch4(df, component):
    out = df.copy()
    out["fch4"] = df[component]
    return out


scenarios_and_patterns = [
    (scenario, pattern) for scenario in OVERSHOOT_SCENARIOS for pattern in PATTERNS
] + [("hist", "stable")]


def load_ch4_model(model: str) -> pd.DataFrame:
    df = []
    for scenario, pattern in scenarios_and_patterns:
        timestring = (
            "time >= 2024 and time <= 2301" if scenario != "hist" else "time < 2024"
        )
        if model == "LPX_Bern" and scenario == "hist":
            tqdm.tqdm.write("        LPX_bern has its historical scenario using ukesm!")
            loading_pattern = "ukesm"
        else:
            loading_pattern = pattern
        fch4_components = {
            component: wr.retrieve_overshoot_variable(
                model=model,
                forcing=loading_pattern,
                simulation=scenario,
                variable=component,
            )
            for component in METHANE_FLUX_COMPONENTS
        }
        fch4_components = {
            component: da.latitudinal_sum()
            .to_frame()
            .resample("YE")
            .mean()
            .query(timestring)
            .assign(model=model, scenario=scenario, pattern=pattern)
            for component, da in fch4_components.items()
            if da.exists()
        }
        if not fch4_components:
            raise ValueError
        tqdm.tqdm.write(
            f"        fch4 consists of {list(fch4_components)} for {scenario}, {pattern}"
        )
        df.append(
            pd.concat(
                add_fch4(df, component) for component, df in fch4_components.items()
            )
            .reset_index()
            .groupby(["time", "model", "scenario", "pattern"], as_index=False)["fch4"]
            .sum()
        )
    return pd.concat(df)


def load_ch4() -> pd.DataFrame:
    df = []
    for model in tqdm.tqdm(wr.models, desc="Loading Global ch4 Flux"):
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        if model == "VISIT_UT":
            tqdm.tqdm.write(
                f"Skipping {model} as it has an inconsistent historical simulation"
            )
            continue
        if model not in MODEL_ORDER:
            tqdm.tqdm.write(f"    Skipping {model}")
            continue
        try:
            tqdm.tqdm.write(f"Loading {model}...")
            data = load_ch4_model(model)
            tqdm.tqdm.write("     Success :)")
            df.append(data)
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("     Failed :(")
            continue
    return pd.concat(df).reset_index()


if __name__ == "__main__":
    df = load_ch4()
    df["year"] = df.time.dt.year
    df.to_csv("non_co2_data/fCH4.csv", index=False)

    df_T = (
        xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
        .to_dataframe("tas_anomaly")
        .reset_index()
    ).query("year >= 2024 and year <= 2300")
    df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))

    df = df.query("scenario != 'hist'").merge(df_T)

    df["rolling_fch4"] = df.groupby(["model", "scenario", "pattern"])["fch4"].transform(
        lambda s: s.rolling(
            LAND_SINK_MEAN_PERIOD, min_periods=LAND_SINK_MEAN_PERIOD, center=True
        ).mean()
    )
    with pd.option_context("display.max_rows", None, "display.max_columns", None):
        print("Initial fch4:")
        print(
            df.query("scenario != 'hist'")
            .groupby(["model", "scenario", "pattern"])["rolling_fch4"]
            .first()
            * PgCH4_to_MtCH4
        )

    plot_df = df.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    plot_df[["fch4", "rolling_fch4"]] *= 1000.0  # Pg/yr -> Tg/yr

    sns.set_context("paper", font_scale=FONT_SCALE)

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="fch4",
        hue="Model",
        style="Scenario",
        palette="deep",
        linewidth=0,
        s=10,
    )

    g.set_axis_labels("Temperature Anomaly (°C)", r"CH$_4$ Flux (TgCH4 / yr)")
    g.savefig("figures/ch4_flux_vs_T.pdf")

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="rolling_fch4",
        hue="Model",
        style="Scenario",
        palette="deep",
        kind="line",
        sort=False,
        errorbar=("pi", 100),
    )
    g.set_axis_labels(
        "Temperature Anomaly (°C)", r"Rolling Mean CH$_4$ Flux (TgCH4 / yr)"
    )
    g.savefig("figures/rolling_ch4_flux_vs_T_errorbar.pdf")

    g = sns.relplot(
        plot_df,
        x="year",
        y="rolling_fch4",
        hue="Model",
        style="Scenario",
        palette="deep",
        kind="line",
        sort=False,
        errorbar=("pi", 100),
    )
    g.set_axis_labels("Year", r"Rolling Mean CH$_4$ Flux (TgCH4 / yr)")
    g.savefig("figures/rolling_ch4_flux_vs_time.pdf")

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="rolling_fch4",
        hue="Model",
        style="Scenario",
        palette="deep",
        kind="line",
        sort=False,
        errorbar=None,
        linewidth=2,
    )
    sns.scatterplot(
        data=plot_df,
        x="tas_anomaly",
        y="fch4",
        hue="Model",
        palette="deep",
        alpha=0.12,
        legend=False,
        ax=g.ax,
    )
    g.set_axis_labels("Temperature Anomaly (°C)", r"CH$_4$ Flux (TgCH4 / yr)")
    g.savefig("figures/rolling_ch4_flux_vs_T.pdf")
