import fair
import numpy as np
import pandas as pd
import seaborn as sns
import xarray as xr
from constants import (
    FORCING_DIR,
    OVERSHOOT_SCENARIO_ORDER,
    PRETTY_PRINTED_SCENARIO_NAMES,
)

SPECIES, PROPERTIES = fair.io.read_properties()
PgCH4_to_MtCH4 = 1000.0


df_T = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
    .to_dataframe("tas_anomaly")
    .reset_index()
).query("year >= 1850 and year <= 2300")
df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))


def run_fair(df_ch4: pd.DataFrame, ch4_2024_ppb: float = 1942.0) -> pd.DataFrame:
    scenarios = df_ch4.scenario.unique()
    f = fair.FAIR(ghg_method="leach2021", temperature_prescribed=True)
    f.define_time(df_ch4.year.min(), df_ch4.year.max() + 1, 1)
    f.define_scenarios(scenarios)
    f.define_configs(["central"])

    f.define_species(["CH4"], {"CH4": PROPERTIES["CH4"]})
    f.allocate()
    f.fill_species_configs()

    years = np.arange(df_ch4.year.min(), df_ch4.year.max() + 1)
    for scenario in scenarios:
        subset = (
            df_ch4.query("scenario == @scenario").set_index("year")["fch4"].sort_index()
        )
        baseline_emissions = df_ch4.query(
            "scenario == @scenario and year <= 1900"
        ).fch4.mean()
        emissions = subset.reindex(years)
        fair.interface.fill(
            f.emissions,
            emissions.to_numpy() * PgCH4_to_MtCH4,
            scenario=scenario,
            config="central",
            specie="CH4",
        )
        fair.interface.fill(
            f.temperature,
            df_T[
                (df_T.scenario == scenario) & (df_T.year >= years.min())
            ].tas_anomaly.to_numpy(),
            scenario=scenario,
            config="central",
            layer=0,
        )

        fair.interface.fill(
            f.species_configs["baseline_emissions"],
            baseline_emissions * PgCH4_to_MtCH4,
            specie="CH4",
        )

    fair.interface.initialise(f.forcing, 0)
    fair.interface.initialise(f.cumulative_emissions, 0)
    fair.interface.initialise(f.ocean_heat_content_change, 0)
    fair.interface.initialise(f.airborne_emissions, 0.0)

    # fair.interface.fill(
    #     f.species_configs["baseline_concentration"], ch4_2024_ppb, specie="CH4"
    # )

    f.override_defaults("additional_data/configs_ensemble.csv")
    f.run()

    concs = (
        f.concentration.sel(specie="CH4", config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe("CH4")
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    forcing = (
        f.forcing.sel(specie="CH4", config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe("forcing")
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    return concs.merge(forcing, on=["year", "scenario"])


if __name__ == "__main__":
    df = pd.read_csv("non_co2_data/fCH4.csv")

    df_hist = df.query("scenario == 'hist'").copy()
    df_scenarios = df.query("scenario != 'hist'").copy()

    df_hist = pd.concat(
        [
            df_hist.assign(scenario=scenario, pattern=pattern)
            for scenario in df_scenarios.scenario.unique()
            for pattern in df_scenarios.pattern.unique()
        ],
        ignore_index=True,
    )

    df = pd.concat([df_hist, df_scenarios], ignore_index=True).reset_index(drop=True)

    ch4 = (
        (df.groupby(["model", "pattern"]).apply(run_fair, include_groups=False))
        .reset_index(level=2, drop=True)
        .reset_index()
    )

    plot_df = ch4.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    sns.set_context("paper", font_scale=2)

    g = sns.relplot(
        plot_df,
        x="year",
        y="CH4",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=("pi", 100),
    )
    g.set_axis_labels("Year", "CH$_4$ Concentration (ppb)")
    g.savefig("figures/ch4_concentration_full.pdf")

    g = sns.relplot(
        plot_df,
        x="year",
        y="forcing",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=("pi", 100),
    )
    g.set_axis_labels("Year", "CH$_4$ Radiative Forcing (W/m2)")
    g.savefig("figures/ch4_forcing_full.pdf")

    plot_df = plot_df.query("year >= 2024")
    plot_df["dCH4"] = plot_df.groupby(["Model", "Scenario", "pattern"]).CH4.transform(
        lambda x: x - x.iloc[0]
    )
    plot_df["dforcing"] = plot_df.groupby(
        ["Model", "Scenario", "pattern"]
    ).forcing.transform(lambda x: x - x.iloc[0])

    g = sns.relplot(
        plot_df,
        x="year",
        y="dCH4",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=None,
        palette="deep",
    )
    g.set_axis_labels("Year", "Change in CH$_4$ Concentration (ppb)")
    g.savefig("figures/ch4_concentration.pdf")

    g = sns.relplot(
        plot_df,
        x="year",
        y="dforcing",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=None,
        palette="deep",
    )
    g.set_axis_labels("Year", "Change in CH$_4$ Radiative Forcing (Wm$^2$)")
    g.savefig("figures/ch4_forcing.pdf")