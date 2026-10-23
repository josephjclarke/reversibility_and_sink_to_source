import fair
import numpy as np
import pandas as pd
import seaborn as sns
import xarray as xr

from constants import (
    FORCING_DIR,
)

# if __name__ == "__main__":
df = pd.read_csv("non_co2_data/fN2O.csv")

df_T = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
    .to_dataframe("tas_anomaly")
    .reset_index()
).query("year >= 2024 and year < 2300")
df_T.scenario = df_T.scenario.map(lambda s: s.lower().replace("-", "_"))
df_T = df_T.query('scenario in ["hl", "l", "hl_cf"]')

datasets = {
    model: group.set_index(["time", "scenario", "pattern"])["fN2O"]
    .to_xarray()
    .rename({"pattern": "config", "time": "timepoints"})
    .expand_dims(specie=["N2O"])
    .transpose("timepoints", "scenario", "config", "specie")
    for model, group in df.groupby("model")
}

df_n2o = df.query("model == 'JSBACH' and pattern == 'ukesm'")
df_n2o["year"] = df_n2o.time.map(lambda s: int(s.split("-")[0]))
df_n2o = df_n2o.drop(columns=["time", "model", "pattern"]).rename(
    columns={"fN2O": "emissions"}
)

scenarios = ["l", "hl", "hl_cf"]
# f = fair.FAIR(ghg_method="leach2021")
f = fair.FAIR(ghg_method="leach2021")
f.define_time(2024, 2300, 1)
f.define_scenarios(scenarios)
f.define_configs(["central"])

species, properties = fair.io.read_properties()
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

n2o_2024_ppb = 337.0
fair.interface.initialise(f.concentration, n2o_2024_ppb, specie="N2O")
fair.interface.initialise(f.forcing, 0)
fair.interface.initialise(f.temperature, 0)
fair.interface.initialise(f.cumulative_emissions, 0)
fair.interface.initialise(f.airborne_emissions, 0.0)
fair.interface.initialise(f.ocean_heat_content_change, 0)
f.override_defaults("configs_ensemble.csv")
f.run()
