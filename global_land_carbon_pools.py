import pandas as pd
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]

from constants import (
    FONT_SCALE,
    MODEL_ORDER,
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
    REVERSIBILITY_SCENARIO_ORDER,
    REVERSIBILITY_SCENARIOS,
)


def load_land_carbon_model(model: str) -> pd.DataFrame:
    df = []
    for scenario in REVERSIBILITY_SCENARIOS:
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


def load_veg_carbon_model(model: str) -> pd.DataFrame:
    df = []
    for scenario in REVERSIBILITY_SCENARIOS:
        for pattern in PATTERNS:
            data = (
                wr.retrieve_overshoot_variable(
                    model=model,
                    forcing=pattern,
                    simulation=scenario,
                    variable="cVeg",
                )
                .latitudinal_sum()
                .to_frame()
                .resample("YE")
                .mean()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            df.append(data)
    return pd.concat(df)


def load_soil_carbon_model(model: str) -> pd.DataFrame:
    df = []
    for scenario in REVERSIBILITY_SCENARIOS:
        for pattern in PATTERNS:
            cSoil_components = {
                pool: wr.retrieve_overshoot_variable(
                    model=model,
                    forcing=pattern,
                    simulation=scenario,
                    variable=pool,
                ).latitudinal_sum()
                for pool in wr.land_carbon_variables(model)
                if pool != "cVeg"
            }
            tqdm.tqdm.write(f"        cSoil consists of {list(cSoil_components)}")
            data = (
                sum(cSoil_components.values())
                .to_frame()
                .resample("YE")
                .mean()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            df.append(data)
    return pd.concat(df)


def load_global_carbon(pool: str) -> pd.DataFrame:
    loader = {
        "cLand": load_land_carbon_model,
        "cVeg": load_veg_carbon_model,
        "cSoil": load_soil_carbon_model,
    }

    df = []
    for model in tqdm.tqdm(wr.models, desc=f"Loading Global {pool}"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"    Skipping {model} as it is not global")
            continue

        if model not in MODEL_ORDER:
            tqdm.tqdm.write(f"    Skipping {model}")
            continue

        try:
            data = loader[pool](model)
            tqdm.tqdm.write("    Success :)")
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue
        df.append(data)
    return pd.concat(df)


def plot_modelpattern_and_take_mean(data, **kwargs):
    sns.lineplot(data=data, units="model|pattern", estimator=None, alpha=0.2, **kwargs)
    sns.lineplot(data=data, estimator="mean", errorbar=None, linewidth=2.5, **kwargs)


if __name__ == "__main__":
    df = (
        load_global_carbon("cLand")
        .merge(load_global_carbon("cVeg"), on=["model", "scenario", "pattern", "time"])
        .merge(load_global_carbon("cSoil"), on=["model", "scenario", "pattern", "time"])
    ).reset_index()

    df[["Land Carbon", "Vegetation Carbon", "Soil Carbon"]] = df.groupby(
        ["model", "scenario", "pattern"]
    )[["land_carbon_PgC", "cVeg", "cSoil"]].transform(
        lambda x: x - x[df.loc[x.index, "time"].dt.year.eq(2024)].iloc[0]
    )

    df.drop(columns=["land_carbon_PgC", "cVeg", "cSoil"], inplace=True)

    df = pd.melt(
        df,
        id_vars=["time", "model", "scenario", "pattern"],
        var_name="pool",
        value_name="carbon",
    )
    df["model|pattern"] = df["model"] + "|" + df["pattern"]

    df.scenario = df.scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    sns.set_context("paper", font_scale=FONT_SCALE)

    g = sns.FacetGrid(
        df,
        row="pool",
        hue="scenario",
        hue_order=REVERSIBILITY_SCENARIO_ORDER,
        row_order=["Land Carbon", "Vegetation Carbon", "Soil Carbon"],
        palette="deep",
        height=3.5,
        aspect=2.0,
        sharey=False,
    )
    g.map_dataframe(plot_modelpattern_and_take_mean, x="time", y="carbon")
    g.set_axis_labels("Year", "Carbon Anomaly (PgC)")
    g.set_titles("{row_name}")
    g.add_legend(title="Scenario", frameon=False)
    g.savefig("figures/global_carbon_changes.pdf")

    print()
    print("=" * 60)
    print(
        df.query("pool != 0")
        .groupby(["model", "pattern", "scenario", "pool"], as_index=False)
        .agg(max_carbon=("carbon", "max"), final_carbon=("carbon", "last"))
        .groupby(["scenario", "pool"], as_index=False)
        .agg(
            mean_max_carbon=("max_carbon", "mean"),
            std_mean_max_carbon=("max_carbon", "std"),
            min_max_carbon=("max_carbon", "min"),
            max_max_carbon=("max_carbon", "max"),
            mean_final_carbon=("final_carbon", "mean"),
            std_mean_final_carbon=("final_carbon", "std"),
            min_final_carbon=("final_carbon", "min"),
            max_final_carbon=("final_carbon", "max"),
        )
    )
    print("=" * 60)
