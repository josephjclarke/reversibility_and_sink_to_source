import fair
import numpy as np
import pandas as pd
import seaborn as sns
import xarray as xr
import matplotlib.pyplot as plt

from constants import (
    FORCING_DIR,
)


# if __name__ == "__main__":
df = pd.read_csv("non_co2_data/fN2O.csv")

df_T = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
    .to_dataframe("tas_anomaly")
    .reset_index()
).query("year >= 2024 and year <= 2300")
df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))


species, properties = fair.io.read_properties()
def run_fair(df_n2o: pd.DataFrame, n2o_2024_ppb:float = 337.0) -> pd.DataFrame:
    scenarios = df_n2o.scenario.unique()
    f = fair.FAIR(ghg_method="leach2021", temperature_prescribed=True)
    f.define_time(2024, 2300, 1)
    f.define_scenarios(scenarios)
    f.define_configs(["central"])

    f.define_species(["N2O"], {"N2O": properties["N2O"]})
    f.allocate()
    f.fill_species_configs()

    for scenario in scenarios:
        subset = (
            df_n2o.query("scenario == @scenario")
            .set_index("year")["emissions"]
            .sort_index()
        )
        years = np.arange(2024, 2300)
        emissions = subset.reindex(years)
        PgN_to_MtN2O = (44.013 / 14.007) * 1000.0
        fair.interface.fill(
            f.emissions,
            emissions.to_numpy() * PgN_to_MtN2O,
            scenario=scenario,
            config="central",
            specie="N2O",
        )
        fair.interface.fill(
            f.temperature,
            df_T[df_T.scenario == scenario].tas_anomaly.to_numpy(),
            scenario=scenario,
            config="central",
            layer=0
        )

    fair.interface.initialise(f.concentration, n2o_2024_ppb, specie="N2O")
    fair.interface.initialise(f.forcing, 0)
    fair.interface.initialise(f.temperature, 0)
    fair.interface.initialise(f.cumulative_emissions, 0)
    fair.interface.initialise(f.ocean_heat_content_change, 0)
    fair.interface.initialise(f.airborne_emissions, 0.0)

    fair.interface.fill(f.species_configs["baseline_concentration"], n2o_2024_ppb, specie="N2O")

    f.override_defaults("configs_ensemble.csv")
    f.run()
    concs = f.concentration.isel(specie=0,config=0).drop_vars(["specie","config"]).to_dataframe("N2O").reset_index().rename(columns={"timebounds" : "year"}) 
    forcing = f.forcing.isel(specie=0,config=0).drop_vars(["specie","config"]).to_dataframe("forcing").reset_index().rename(columns={"timebounds" : "year"}) 
    return concs.merge(forcing, on=["year", "scenario"])

df["year"] = df.time.map(lambda s: int(s.split("-")[0]))
df = df.drop(columns="time").rename(columns={"fN2O": "emissions"})
n2o = df.groupby(["model", "pattern"]).apply(run_fair, include_groups=False).reset_index()
sns.relplot(n2o, x="year", y="N2O", hue="scenario", style="pattern", col="model", col_wrap=3, kind="line")
plt.show()

frame = n2o.merge(df_T, on=["scenario", "year"])

sns.relplot(frame,x="year", y="N2O",style="scenario", hue="model",palette="deep", kind="line")
plt.show()

sns.relplot(df,x="year", y="emissions",style="scenario", hue="model",palette="deep", kind="line")
plt.show()

sns.relplot(frame,x="tas_anomaly", y="N2O",style="scenario", hue="model",palette="deep", kind="line",sort=False)
plt.show()

sns.relplot(df.merge(df_T, on=["scenario" ,"year"]),x="tas_anomaly", y="emissions",style="scenario", hue="model",palette="deep", kind="line", sort=False)
plt.show()

sns.relplot(frame,x="tas_anomaly", y="forcing",style="scenario", hue="model",palette="deep", kind="line",sort=False)
plt.show()

sns.relplot(df.merge(df_T, on=["scenario" ,"year"]),x="tas_anomaly", y="emissions",col="scenario", hue="model",palette="deep", kind="scatter", facet_kws=dict(sharex=False), linewidth=0)
