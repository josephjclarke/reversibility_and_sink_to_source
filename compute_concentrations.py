import fair
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import wiemip_registry as wr  # type: ignore
import xarray as xr

from constants import (
    FONT_SCALE,
    LAND_SINK_MEAN_PERIOD,
    MODEL_ORDER,
    OVERSHOOT_SCENARIO_ORDER,
)

SPECIES, PROPERTIES = fair.io.read_properties()
PgCH4_to_MtCH4 = 1000.0
PgN_to_MtN2O = 1000.0 * wr.const.N2O_PER_N


def load_emissions(gas: str) -> pd.DataFrame:
    emissions = pd.read_csv(
        "additional_data/forcing/emissions_1750-2500_WIEMIP_v1.6.0.csv"
    )
    id_vars = [
        "model",
        "long_scenario",
        "region",
        "variable",
        "unit",
        "scenario",
    ]
    tidy = emissions.melt(
        id_vars=id_vars,
        var_name="year",
        value_name="flux",
    )
    tidy["year"] = tidy["year"].astype("float")
    tidy["year"] -= 0.5
    return tidy.query("variable == @gas")


def load_temps() -> pd.DataFrame:
    da = xr.open_dataarray("additional_data/forcing/WIEMIP_GMT_sampled_V0.nc")
    return da.to_dataframe("tas").reset_index()


def run_fair(
    gas: str,
    scenarios: list[str],
    anthro_emissions: pd.DataFrame,
    temps: pd.DataFrame,
    baseline_emissions: float,
) -> pd.DataFrame:
    start_year = temps.year.min()

    f = fair.FAIR(ghg_method="leach2021", temperature_prescribed=True)
    f.define_time(start_year, temps.year.max(), 1)
    f.define_scenarios(scenarios)
    f.define_configs(["central"])

    f.define_species([gas], {gas: PROPERTIES[gas]})
    f.allocate()
    f.fill_species_configs()

    for scenario in scenarios:
        emissions = anthro_emissions.query(
            "(scenario == @scenario) and (@start_year <= year <= 2300)"
        ).flux
        fair.interface.fill(
            f.emissions,
            emissions.to_numpy(),
            scenario=scenario,
            config="central",
            specie=gas,
        )
        fair.interface.fill(
            f.temperature,
            temps.query(
                "(scenario == @scenario) and (@start_year <= year <= 2301)"
            ).tas.to_numpy(),
            scenario=scenario,
            config="central",
            layer=0,
        )
        fair.interface.fill(
            f.species_configs["baseline_emissions"],
            baseline_emissions,
            specie=gas,
        )

    fair.interface.initialise(f.forcing, 0)
    fair.interface.initialise(f.cumulative_emissions, 0)
    fair.interface.initialise(f.ocean_heat_content_change, 0)
    fair.interface.initialise(f.airborne_emissions, 0.0)

    f.override_defaults("additional_data/configs_ensemble.csv")
    f.run()

    concs = (
        f.concentration.sel(specie=gas, config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe(gas)
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    forcing = (
        f.forcing.sel(specie=gas, config="central")
        .drop_vars(["specie", "config"])
        .to_dataframe("forcing")
        .reset_index()
        .rename(columns={"timebounds": "year"})
    )
    return concs.merge(forcing, on=["year", "scenario"])


def compute_concentrations_with_and_without(gas: str, df: pd.DataFrame) -> pd.DataFrame:
    scenarios = ["VL", "L", "ML", "HL"]
    anthro_emissions = load_emissions(gas)
    temps = load_temps()

    if gas == "N2O":
        anthro_emissions["flux"] /= 1000.0  # kt -> Mt

    baseline_emissions = df.query("year <= 1870").flux.mean()

    wie = anthro_emissions[["scenario", "year", "flux"]].merge(
        df[["scenario", "year", "flux"]],
        on=["scenario", "year"],
        how="left",
        suffixes=("_anthro", "_land"),
    )
    wie["flux"] = wie["flux_anthro"] + wie["flux_land"].fillna(baseline_emissions)

    no_wies = run_fair(gas, scenarios, anthro_emissions, temps, 0.0)
    yes_wies = run_fair(gas, scenarios, wie, temps, baseline_emissions)

    combined = no_wies.merge(
        yes_wies,
        on=["year", "scenario"],
        how="inner",
        suffixes=("_anthro", "_pluswie"),
    )
    combined[f"d{gas}"] = combined[f"{gas}_pluswie"] - combined[f"{gas}_anthro"]
    combined["dforcing"] = combined["forcing_pluswie"] - combined["forcing_anthro"]

    return combined


def compute_concs(gas: str) -> pd.DataFrame:
    df = load_flux(gas)
    return (
        (
            df.groupby(["model", "pattern"]).apply(
                lambda frame: compute_concentrations_with_and_without(gas, frame),
                include_groups=False,
            )
        )
        .reset_index(level=2, drop=True)
        .reset_index()
    )


def load_flux(gas):
    flux_names = {"CH4": "fch4", "N2O": "fN2O"}
    conversion_factors = {"CH4": PgCH4_to_MtCH4, "N2O": PgN_to_MtN2O}
    df = pd.read_csv(f"non_co2_data/f{gas}.csv")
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
    df.scenario = df.scenario.str.upper()
    df = df.rename(columns={flux_names[gas]: "flux"})
    df["flux"] *= conversion_factors[gas]
    return df


if __name__ == "__main__":
    ch4 = compute_concs("CH4")
    n2o = compute_concs("N2O")

    sns.set_context("paper", font_scale=FONT_SCALE)
    dfmapping = {"CH4": ch4.query("year >= 2024"), "N2O": n2o.query("year >= 2024")}
    for gas in ["CH4", "N2O"]:
        flux = load_flux(gas).merge(load_temps()).query("year >= 2024")
        flux["rolling"] = flux.groupby(["model", "scenario", "pattern"])[
            "flux"
        ].transform(
            lambda s: s.rolling(
                LAND_SINK_MEAN_PERIOD,
                min_periods=LAND_SINK_MEAN_PERIOD,
                center=True,
            ).mean()
        )
        flux = flux.rename(columns={"model": "Model", "scenario": "Scenario"})
        conc_and_forcing = dfmapping[gas].rename(
            columns={"model": "Model", "scenario": "Scenario"}
        )

        fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(20, 8))

        palette = {
            m: c
            for m, c in zip(
                MODEL_ORDER, sns.color_palette("deep", n_colors=len(MODEL_ORDER))
            )
            if m in conc_and_forcing["Model"].unique()
        }
        shared = {
            "hue": "Model",
            "style": "Scenario",
            "style_order": OVERSHOOT_SCENARIO_ORDER[::-1],
            "palette": palette,
            "errorbar": None,
        }
        sns.lineplot(
            data=flux,
            x="tas",
            y="rolling",
            sort=False,
            linewidth=2,
            legend=False,
            ax=ax1,
            **shared,
        )
        sns.scatterplot(
            data=flux,
            x="tas",
            y="flux",
            hue="Model",
            palette="deep",
            alpha=0.12,
            legend=False,
            ax=ax1,
            hue_order=MODEL_ORDER,
        )
        ax1.set(
            xlabel="Temperature Anomaly (°C)",
            ylabel=r" Flux of CH$_4$ (Mt CH$_4$ / yr)"
            if gas == "CH4"
            else r" Flux of N$_2$O (Mt N$_2$O / yr)",
        )

        sns.lineplot(
            data=conc_and_forcing, x="year", y=f"d{gas}", ax=ax2, legend=False, **shared
        )
        ax2.set(
            xlabel="Year",
            ylabel=r"Difference in CH$_4$ Concentration (ppb)"
            if gas == "CH4"
            else r"Difference in N$_2$O Concentration (ppb)",
        )

        sns.lineplot(data=conc_and_forcing, x="year", y="dforcing", ax=ax3, **shared)
        ax3.set(
            xlabel="Year",
            ylabel=r"Difference in Radiative Forcing (Wm$^{-2}$)",
        )

        sns.move_legend(ax3, "center left", bbox_to_anchor=(1, 0.5), frameon=False)
        sns.despine(fig=fig)
        fig.savefig(
            f"figures/{gas}_conc_forcing_flux_all_scenarios.pdf", bbox_inches="tight"
        )

        conc_col = f"d{gas}"

        max_conc = (
            conc_and_forcing.groupby(["Model", "Scenario"])[conc_col]
            .max()
            .unstack("Scenario")
        )

        print(f"\n{gas}: Maximum concentration contribution (ppb)")
        print(max_conc.to_string())

        final_year = conc_and_forcing["year"].max()

        final_conc = (
            conc_and_forcing.query("year == @final_year")
            .groupby(["Model", "Scenario"])[conc_col]
            .mean()
            .unstack("Scenario")
        )
        final_conc["HL - L"] = final_conc["HL"] - final_conc["L"]

        print(f"\n{gas}: Final concentration difference (HL - L), {final_year}")
        print(final_conc[["HL", "L", "HL - L"]].to_string())

    dfmapping = {
        "CH4": ch4.query("year >= 2024 and scenario in ['HL', 'L']"),
        "N2O": n2o.query("year >= 2024 and scenario in ['HL', 'L']"),
    }
    for gas in ["CH4", "N2O"]:
        flux = load_flux(gas).merge(load_temps()).query("year >= 2024")
        flux["rolling"] = flux.groupby(["model", "scenario", "pattern"])[
            "flux"
        ].transform(
            lambda s: s.rolling(
                LAND_SINK_MEAN_PERIOD,
                min_periods=LAND_SINK_MEAN_PERIOD,
                center=True,
            ).mean()
        )
        flux = flux.rename(columns={"model": "Model", "scenario": "Scenario"})
        conc_and_forcing = dfmapping[gas].rename(
            columns={"model": "Model", "scenario": "Scenario"}
        )

        fig, axes = plt.subplot_mosaic(
            [["flux", "flux"], ["conc", "forcing"]],
            figsize=(14, 12),
            gridspec_kw={"hspace": 0.25, "wspace": 0.25},
        )
        ax1, ax2, ax3 = axes["flux"], axes["conc"], axes["forcing"]

        palette = {
            m: c
            for m, c in zip(
                MODEL_ORDER, sns.color_palette("deep", n_colors=len(MODEL_ORDER))
            )
            if m in conc_and_forcing["Model"].unique()
        }
        shared = {
            "hue": "Model",
            "style": "Scenario",
            "style_order": ["HL", "L"],
            "palette": palette,
        }
        sns.lineplot(
            data=flux.query("Scenario in ['L','HL']"),
            x="tas",
            y="rolling",
            sort=False,
            linewidth=2,
            legend=False,
            ax=ax1,
            **shared,
            errorbar=None,
        )
        sns.scatterplot(
            data=flux,
            x="tas",
            y="flux",
            hue="Model",
            palette="deep",
            alpha=0.12,
            legend=False,
            ax=ax1,
            hue_order=MODEL_ORDER,
        )
        ax1.set(
            xlabel="Temperature Anomaly (°C)",
            ylabel=r" Flux of CH$_4$ (Mt CH$_4$ / yr)"
            if gas == "CH4"
            else r" Flux of N$_2$O (Mt N$_2$O / yr)",
        )

        sns.lineplot(
            data=conc_and_forcing,
            x="year",
            y=f"d{gas}",
            ax=ax2,
            legend=False,
            **shared,
            errorbar=("pi", 100),
        )
        ax2.set(
            xlabel="Year",
            ylabel=r"Difference in CH$_4$ Concentration (ppb)"
            if gas == "CH4"
            else r"Difference in N$_2$O Concentration (ppb)",
        )

        sns.lineplot(
            data=conc_and_forcing,
            x="year",
            y="dforcing",
            ax=ax3,
            **shared,
            errorbar=("pi", 100),
        )
        ax3.set(
            xlabel="Year",
            ylabel=r"Difference in Radiative Forcing (Wm$^{-2}$)",
        )

        handles, labels = ax3.get_legend_handles_labels()
        ax3.get_legend().remove()
        fig.legend(
            handles,
            labels,
            loc="center left",
            bbox_to_anchor=(0.91, 0.5),
            frameon=False,
        )
        sns.despine(fig=fig)
        fig.savefig(f"figures/{gas}_conc_forcing_flux.pdf", bbox_inches="tight")

    dfmapping = {
        "CH4": ch4.query("year >= 2024 and scenario in ['ML', 'VL']"),
        "N2O": n2o.query("year >= 2024 and scenario in ['ML', 'VL']"),
    }
    for gas in ["CH4", "N2O"]:
        flux = load_flux(gas).merge(load_temps()).query("year >= 2024")
        flux["rolling"] = flux.groupby(["model", "scenario", "pattern"])[
            "flux"
        ].transform(
            lambda s: s.rolling(
                LAND_SINK_MEAN_PERIOD,
                min_periods=LAND_SINK_MEAN_PERIOD,
                center=True,
            ).mean()
        )
        flux = flux.rename(columns={"model": "Model", "scenario": "Scenario"})
        conc_and_forcing = dfmapping[gas].rename(
            columns={"model": "Model", "scenario": "Scenario"}
        )

        fig, axes = plt.subplot_mosaic(
            [["flux", "flux"], ["conc", "forcing"]],
            figsize=(14, 12),
            gridspec_kw={"hspace": 0.25, "wspace": 0.25},
        )
        ax1, ax2, ax3 = axes["flux"], axes["conc"], axes["forcing"]

        palette = {
            m: c
            for m, c in zip(
                MODEL_ORDER, sns.color_palette("deep", n_colors=len(MODEL_ORDER))
            )
            if m in conc_and_forcing["Model"].unique()
        }
        shared = {
            "hue": "Model",
            "style": "Scenario",
            "style_order": ["ML", "VL"],
            "palette": palette,
        }
        sns.lineplot(
            data=flux.query("Scenario in ['ML','VL']"),
            x="tas",
            y="rolling",
            sort=False,
            linewidth=2,
            legend=False,
            ax=ax1,
            **shared,
            errorbar=None,
        )
        sns.scatterplot(
            data=flux,
            x="tas",
            y="flux",
            hue="Model",
            palette="deep",
            alpha=0.12,
            legend=False,
            ax=ax1,
            hue_order=MODEL_ORDER,
        )
        ax1.set(
            xlabel="Temperature Anomaly (°C)",
            ylabel=r" Flux of CH$_4$ (Mt CH$_4$ / yr)"
            if gas == "CH4"
            else r" Flux of N$_2$O (Mt N$_2$O / yr)",
        )

        sns.lineplot(
            data=conc_and_forcing,
            x="year",
            y=f"d{gas}",
            ax=ax2,
            legend=False,
            **shared,
            errorbar=("pi", 100),
        )
        ax2.set(
            xlabel="Year",
            ylabel=r"Difference in CH$_4$ Concentration (ppb)"
            if gas == "CH4"
            else r"Difference in N$_2$O Concentration (ppb)",
        )

        sns.lineplot(
            data=conc_and_forcing,
            x="year",
            y="dforcing",
            ax=ax3,
            **shared,
            errorbar=("pi", 100),
        )
        ax3.set(
            xlabel="Year",
            ylabel=r"Difference in Radiative Forcing (Wm$^{-2}$)",
        )

        handles, labels = ax3.get_legend_handles_labels()
        ax3.get_legend().remove()
        fig.legend(
            handles,
            labels,
            loc="center left",
            bbox_to_anchor=(0.91, 0.5),
            frameon=False,
        )
        sns.despine(fig=fig)
        fig.savefig(
            f"supplement/figures/{gas}_conc_forcing_flux_ml_vl.pdf", bbox_inches="tight"
        )

    dfmapping = {"CH4": ch4, "N2O": n2o}
    for gas in ["CH4", "N2O"]:
        flux = load_flux(gas).merge(load_temps())
        g = sns.relplot(flux, x="tas", y="flux", hue="pattern", col="model")
        g.savefig(f"figures/{gas}_flux_tas.pdf")

        g = sns.relplot(
            flux, x="year", y="flux", hue="pattern", col="scenario", row="model"
        )
        g.savefig(f"figures/{gas}_flux_time.pdf")

        g = sns.relplot(
            dfmapping[gas].melt(
                id_vars=["year", "scenario", "model"],
                value_vars=[f"{gas}_anthro", f"{gas}_pluswie"],
                var_name="variable",
                value_name=gas,
            ),
            x="year",
            y=gas,
            hue="variable",
            col="scenario",
            row="model",
            errorbar=None,
            kind="line",
        )
        g.savefig(f"figures/{gas}_concs.pdf")
