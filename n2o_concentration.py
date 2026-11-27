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
PgN_to_MtN2O = 1000.0 * (44.013 / 28.014)


df_T = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
    .to_dataframe("tas_anomaly")
    .reset_index()
).query("year >= 1850 and year <= 2300")
df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))


def run_fair(df_n2o: pd.DataFrame, n2o_2024_ppb: float = 337.7) -> pd.DataFrame:
    scenarios = df_n2o.scenario.unique()
    f = fair.FAIR(ghg_method="leach2021", temperature_prescribed=True)
    f.define_time(df_n2o.year.min(), df_n2o.year.max() + 1, 1)
    f.define_scenarios(scenarios)
    f.define_configs(["central"])

    f.define_species(["N2O"], {"N2O": PROPERTIES["N2O"]})
    f.allocate()
    f.fill_species_configs()

    years = np.arange(df_n2o.year.min(), df_n2o.year.max() + 1)
    for scenario in scenarios:
        subset = (
            df_n2o.query("scenario == @scenario").set_index("year")["fN2O"].sort_index()
        )
        baseline_emissions = df_n2o.query(
            "scenario == @scenario and year <= 1900"
        ).fN2O.mean()
        emissions = subset.reindex(years)
        fair.interface.fill(
            f.emissions,
            emissions.to_numpy() * PgN_to_MtN2O,
            scenario=scenario,
            config="central",
            specie="N2O",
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
            baseline_emissions * PgN_to_MtN2O,
            specie="N2O",
        )

    # fair.interface.initialise(f.concentration, n2o_2024_ppb, specie="N2O")
    fair.interface.initialise(f.forcing, 0)
    fair.interface.initialise(f.cumulative_emissions, 0)
    fair.interface.initialise(f.ocean_heat_content_change, 0)
    fair.interface.initialise(f.airborne_emissions, 0.0)

    # fair.interface.fill(
    #     f.species_configs["baseline_concentration"], n2o_2024_ppb, specie="N2O"
    # )

    f.override_defaults("additional_data/configs_ensemble.csv")
    f.run()

    concs = (
        f.concentration.sel(specie="N2O", config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe("N2O")
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    forcing = (
        f.forcing.sel(specie="N2O", config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe("forcing")
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    return concs.merge(forcing, on=["year", "scenario"])


if __name__ == "__main__":
    df = pd.read_csv("non_co2_data/fN2O.csv")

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

    n2o = (
        (df.groupby(["model", "pattern"]).apply(run_fair, include_groups=False))
        .reset_index(level=2, drop=True)
        .reset_index()
    )

    plot_df = n2o.rename(columns={"model": "Model", "scenario": "Scenario"})
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    sns.set_context("paper")

    g = sns.relplot(
        plot_df,
        x="year",
        y="N2O",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=("pi", 100),
    )
    g.set_axis_labels("Year", "N$_2$O Concentration (ppb)")
    g.savefig("figures/n2o_concentration_full.pdf")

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
    g.set_axis_labels("Year", "N$_2$O Radiative Forcing (W/m2)")
    g.savefig("figures/n2o_forcing_full.pdf")

    plot_df = plot_df.query("year >= 2024")
    plot_df["dN2O"] = plot_df.groupby(["Model", "Scenario", "pattern"]).N2O.transform(
        lambda x: x - x.iloc[0]
    )
    plot_df["dforcing"] = plot_df.groupby(
        ["Model", "Scenario", "pattern"]
    ).forcing.transform(lambda x: x - x.iloc[0])

    g = sns.relplot(
        plot_df,
        x="year",
        y="dN2O",
        hue="Model",
        style="Scenario",
        style_order=OVERSHOOT_SCENARIO_ORDER[::-1],
        kind="line",
        errorbar=None,
        palette="deep",
    )
    g.set_axis_labels("Year", "Change in N$_2$O Concentration (ppb)")
    g.savefig("figures/n2o_concentration.pdf")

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
    g.set_axis_labels("Year", "Change in N$_2$O Radiative Forcing (Wm$^2$)")
    g.savefig("figures/n2o_forcing.pdf")

    flux_df = df_scenarios.merge(df_T)
    flux_df["rolling_fN2O"] = flux_df.groupby(["model", "scenario", "pattern"])[
        "fN2O"
    ].transform(
        lambda s: s.rolling(
            LAND_SINK_MEAN_PERIOD, min_periods=LAND_SINK_MEAN_PERIOD, center=True
        ).mean()
    )
    flux_df = flux_df.rename(columns={"model": "Model", "scenario": "Scenario"})
    flux_df.Scenario = flux_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    flux_df[["fN2O", "rolling_fN2O"]] *= 1000.0  # Pg/yr -> Tg/yr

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
        y="rolling_fN2O",
        sort=False,
        linewidth=2,
        legend=False,
        ax=ax1,
        **shared,
    )
    sns.scatterplot(
        data=flux_df,
        x="tas_anomaly",
        y="fN2O",
        hue="Model",
        palette="deep",
        alpha=0.12,
        legend=False,
        ax=ax1,
    )
    ax1.set(
        xlabel="Temperature Anomaly (°C)",
        ylabel=r"N$_2$O Flux (Tg N / yr)",
    )

    sns.lineplot(data=plot_df, x="year", y="dN2O", ax=ax2, **shared)
    ax2.set(
        xlabel="Year",
        ylabel=r"Change in N$_2$O Concentration (ppb)",
    )

    sns.move_legend(ax2, "center left", bbox_to_anchor=(1, 0.5), frameon=False)
    sns.despine(fig=fig)
    fig.savefig("figures/n2o_flux_and_conc.pdf", bbox_inches="tight")
