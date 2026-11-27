import fair
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import xarray as xr

from constants import (
    FORCING_DIR,
    LAND_SINK_MEAN_PERIOD,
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

    sns.set_context("paper")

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

    flux_df = df_scenarios.merge(df_T)
    flux_df["rolling_fch4"] = flux_df.groupby(["model", "scenario", "pattern"])[
        "fch4"
    ].transform(
        lambda s: s.rolling(
            LAND_SINK_MEAN_PERIOD, min_periods=LAND_SINK_MEAN_PERIOD, center=True
        ).mean()
    )
    flux_df = flux_df.rename(columns={"model": "Model", "scenario": "Scenario"})
    flux_df.Scenario = flux_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    flux_df[["fch4", "rolling_fch4"]] *= 1000.0  # Pg/yr -> Tg/yr

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    shared = {
        "hue": "Model",
        "style": "Scenario",
        "style_order": OVERSHOOT_SCENARIO_ORDER[::-1],
        "palette": "deep",
        "errorbar": None,
    }

    sns.lineplot(
        data=flux_df,
        x="tas_anomaly",
        y="rolling_fch4",
        sort=False,
        linewidth=2,
        legend=False,
        ax=ax1,
        **shared,
    )
    sns.scatterplot(
        data=flux_df,
        x="tas_anomaly",
        y="fch4",
        hue="Model",
        palette="deep",
        alpha=0.12,
        legend=False,
        ax=ax1,
    )
    ax1.set(
        xlabel="Temperature Anomaly (°C)",
        ylabel=r"CH$_4$ Flux (TgCH$_4$ / yr)",
    )

    sns.lineplot(data=plot_df, x="year", y="dCH4", ax=ax2, **shared)
    ax2.set(
        xlabel="Year",
        ylabel=r"Change in CH$_4$ Concentration (ppb)",
    )

    sns.move_legend(ax2, "center left", bbox_to_anchor=(1, 0.5), frameon=False)
    sns.despine(fig=fig)
    fig.savefig("figures/ch4_flux_and_conc.pdf", bbox_inches="tight")
