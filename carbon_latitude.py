import numpy as np
import pandas as pd
import seaborn as sns
import tqdm

# pyrefly: ignore[missing-import]
import wiemip_registry as wr

from constants import (
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
    REVERSIBILITY_SCENARIO_ORDER,
    REVERSIBILITY_SCENARIOS,
    year_of_peak,
)

GROUP_COLS = ["time", "model", "scenario", "pattern", "model|pattern", "year"]
VALUE_COLS = ["Vegetation Carbon", "Soil Carbon", "Land Carbon"]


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
                .weighted_dataarray()
                .sum("lon")
                .resample(time="YE")
                .mean()
                .drop_vars(["spatial_ref", "band"], errors="ignore")
                .to_dataframe(name="cVeg")
                .reset_index()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            data["cVeg"] /= wr.const.PG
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
                )
                .weighted_dataarray()
                .sum("lon")
                for pool in wr.land_carbon_variables(model)
                if pool != "cVeg"
            }
            tqdm.tqdm.write(f"        cSoil consists of {list(cSoil_components)}")
            data = (
                sum(cSoil_components.values())
                .resample(time="YE")
                .mean()
                .drop_vars(["spatial_ref", "band"], errors="ignore")
                .to_dataframe(name="cSoil")
                .reset_index()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            data["cSoil"] /= wr.const.PG
            df.append(data)
    return pd.concat(df)


def load_carbon():
    dfv = []
    for model in tqdm.tqdm(wr.models, desc="Loading Veg Carbon"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        try:
            veg = load_veg_carbon_model(model)
            tqdm.tqdm.write("    Success :)")
            dfv.append(veg)
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue
    df_veg = pd.concat(dfv)

    dfs = []
    for model in tqdm.tqdm(wr.models, desc="Loading Soil Carbon"):
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        try:
            soil = load_soil_carbon_model(model)
            tqdm.tqdm.write("    Success :)")
            dfs.append(soil)
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write(f"Failed to load {model}")
            tqdm.tqdm.write("    Failure :(")
            continue
    df_soil = pd.concat(dfs)

    return df_veg.merge(
        df_soil, on=["model", "scenario", "pattern", "time", "lat"]
    ).assign(cLand=lambda x: x.cVeg + x.cSoil)


def regrid_group_melted(g):
    g = g.sort_values("lat")
    out = {"lat": REGRID_LAT}
    v = "carbon"
    out[v] = np.interp(REGRID_LAT, g["lat"].values, g[v].values)
    return pd.DataFrame(out)


def regrid_melted(data):
    return (
        data.groupby(
            GROUP_COLS + ["pool"],
            sort=False,
            observed=True,
        )
        .apply(regrid_group_melted, include_groups=False)
        .reset_index(level=-1, drop=True)
        .reset_index()
    )


def plot_models_and_mean_melted(data, **kwargs):
    sns.lineplot(data=data, units="model|pattern", estimator=None, alpha=0.1, **kwargs)
    sns.lineplot(
        data=regrid_melted(data),
        estimator="mean",
        errorbar=None,
        linewidth=2.5,
        **kwargs,
    )


if __name__ == "__main__":
    df = load_carbon()

    df[["Land Carbon", "Vegetation Carbon", "Soil Carbon"]] = df.groupby(
        ["model", "scenario", "pattern", "lat"]
    )[["cLand", "cVeg", "cSoil"]].transform(
        lambda x: x - x[df.loc[x.index, "time"].dt.year.eq(2024)].iloc[0]
    )

    df.drop(columns=["cLand", "cVeg", "cSoil"], inplace=True)

    years_to_plot_with_names = {
        year_of_peak("hl"): "HL Peak Year",
        year_of_peak("hl") + 100: "HL Peak Year + 100",
        year_of_peak("hl") + 200: "HL Peak Year + 200",
    }
    years_to_plot = list(years_to_plot_with_names)
    print("Plotting years {years_to_plot}")

    df = df.assign(year=lambda x: x["time"].dt.year).query("year in @years_to_plot")
    df["model|pattern"] = df["model"] + "|" + df["pattern"]

    REGRID_LAT = np.arange(df.lat.min(), df.lat.max(), 1.0)

    melted = df.melt(
        id_vars=GROUP_COLS + ["lat"],
        value_vars=VALUE_COLS,
        var_name="pool",
        value_name="carbon",
    )
    melted["scenario"] = melted["scenario"].map(PRETTY_PRINTED_SCENARIO_NAMES)

    g = sns.FacetGrid(
        melted,
        col="year",
        row="pool",
        hue="scenario",
        hue_order=REVERSIBILITY_SCENARIO_ORDER,
        col_order=years_to_plot,
        row_order=["Land Carbon", "Vegetation Carbon", "Soil Carbon"],
        height=4,
        aspect=1.2,
        palette="deep",
    )

    g.map_dataframe(plot_models_and_mean_melted, x="carbon", y="lat", orient="y")
    g.set_axis_labels("", "")
    g.set_titles(col_template="{col_name}", row_template="")
    for ax in g.axes[:, 0]:
        ax.set_ylabel("Latitude (°)")

    for ax in g.axes[-1, :]:
        ax.set_xlabel("Carbon (PgC / °)")

    g.set_titles("")
    for ax, year in zip(g.axes[0], g.col_names):
        ax.set_title(years_to_plot_with_names[int(year)])

    for ax, pool in zip(
        g.axes[:, 0], ["Land Carbon", "Vegetation Carbon", "Soil Carbon"]
    ):
        ax.annotate(
            pool,
            xy=(0, 0.5),
            xycoords="axes fraction",
            xytext=(-55, 0),
            textcoords="offset points",
            ha="right",
            va="center",
            rotation=90,
        )

    g.savefig("figures/carbon_vs_latitude.pdf")
