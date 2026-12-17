import pandas as pd
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]
import xarray as xr

from compute_concentrations import PgN_to_MtN2O
from constants import (
    FONT_SCALE,
    FORCING_DIR,
    LAND_SINK_MEAN_PERIOD,
    MODEL_ORDER,
    OVERSHOOT_SCENARIOS,
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
)

N2O_FLUX_COMPONENTS = ["fN2O", "fN2OFire"]


def add_fn2o(df, component):
    out = df.copy()
    out["fN2O"] = df[component]
    return out


scenarios_and_patterns = [
    (scenario, pattern) for scenario in OVERSHOOT_SCENARIOS for pattern in PATTERNS
] + [("hist", "stable")]


def load_N2O_model(model: str) -> pd.DataFrame:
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
        fn2o_components = {
            component: wr.retrieve_overshoot_variable(
                model=model,
                forcing=loading_pattern,
                simulation=scenario,
                variable=component,
            )
            for component in N2O_FLUX_COMPONENTS
        }
        fn2o_components = {
            component: da.latitudinal_sum()
            .to_frame()
            .resample("YE")
            .mean()
            .query(timestring)
            .assign(model=model, scenario=scenario, pattern=pattern)
            for component, da in fn2o_components.items()
            if da.exists()
        }
        if not fn2o_components:
            raise ValueError
        tqdm.tqdm.write(
            f"        fn2o consists of {list(fn2o_components)} for {scenario}, {pattern}"
        )
        df.append(
            pd.concat(
                add_fn2o(df, component) for component, df in fn2o_components.items()
            )
            .reset_index()
            .groupby(["time", "model", "scenario", "pattern"], as_index=False)["fN2O"]
            .sum()
        )
    return pd.concat(df)


def load_N2O() -> pd.DataFrame:
    dfn = []
    for model in tqdm.tqdm(wr.models, desc="Loading Global N2O Flux"):
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        if model not in MODEL_ORDER:
            tqdm.tqdm.write(f"    Skipping {model}")
            continue
        try:
            tqdm.tqdm.write(f"Loading {model}...")
            data = load_N2O_model(model)
            tqdm.tqdm.write("     Success :)")
            dfn.append(data)
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("     Failed :(")
            continue
    return pd.concat(dfn).reset_index()


if __name__ == "__main__":
    df = load_N2O()
    df["year"] = df.time.dt.year
    df.to_csv("non_co2_data/fN2O.csv", index=False)

    df_T = (
        xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
        .to_dataframe("tas_anomaly")
        .reset_index()
    ).query("year >= 2024 and year <= 2300")
    df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))

    df = df.query("scenario != 'hist'").merge(df_T)
    df["rolling_fN2O"] = df.groupby(["model", "scenario", "pattern"])["fN2O"].transform(
        lambda s: s.rolling(
            LAND_SINK_MEAN_PERIOD, min_periods=LAND_SINK_MEAN_PERIOD, center=True
        ).mean()
    )

    with pd.option_context("display.max_rows", None, "display.max_columns", None):
        print("Initial fn2o:")
        print(
            df.query("scenario != 'hist'")
            .groupby(["model", "scenario", "pattern"])["rolling_fN2O"]
            .first()
            * PgN_to_MtN2O
        )

    plot_df = df.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    plot_df[["fN2O", "rolling_fN2O"]] *= 1000.0  # Pg/yr -> Tg/yr

    sns.set_context("paper", font_scale=FONT_SCALE)

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="fN2O",
        hue="Model",
        style="Scenario",
        palette="deep",
        linewidth=0,
        s=10,
    )

    g.set_axis_labels("Temperature Anomaly (°C)", r"N$_2$O Flux (PgN / yr)")
    g.savefig("figures/n2o_flux_vs_T.pdf")

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="rolling_fN2O",
        hue="Model",
        style="Scenario",
        palette="deep",
        kind="line",
        sort=False,
        errorbar=("pi", 100),
    )
    g.set_axis_labels(
        "Temperature Anomaly (°C)", r"Rolling Mean N$_2$O Flux (PgN / yr)"
    )
    g.savefig("figures/rolling_n2o_flux_vs_T_with_errorbar.pdf")

    g = sns.relplot(
        plot_df,
        x="year",
        y="rolling_fN2O",
        hue="Model",
        style="Scenario",
        palette="deep",
        kind="line",
        sort=False,
        errorbar=("pi", 100),
    )
    g.set_axis_labels("Year", r"Rolling Mean N$_2$O Flux (PgN / yr)")
    g.savefig("figures/rolling_n2o_flux_vs_time.pdf")

    g = sns.relplot(
        plot_df,
        x="tas_anomaly",
        y="rolling_fN2O",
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
        y="fN2O",
        hue="Model",
        style="Scenario",
        palette="deep",
        alpha=0.12,
        legend=False,
        ax=g.ax,
    )
    g.set_axis_labels("Temperature Anomaly (°C)", r"N$_2$O Flux (PgN / yr)")
    g.savefig("figures/rolling_n2o_flux_vs_T.pdf")
