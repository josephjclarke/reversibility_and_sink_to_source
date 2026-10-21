import cartopy.crs as ccrs
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import tqdm

# pyrefly: ignore[missing-import]
import wiemip_registry as wr
import xarray as xr

from constants import PATTERNS, REVERSIBILITY_SCENARIOS, year_of_peak

year_labels = {
    year_of_peak("hl"): "HL Peak Year",
    year_of_peak("hl") + 100: "HL Peak Year + 100",
    year_of_peak("hl") + 200: "HL Peak Year + 200",
}
years_to_plot = list(year_labels)


def load_variable_from_model(model: str, variable: str) -> xr.Dataset:
    data = []
    for scenario in REVERSIBILITY_SCENARIOS:
        for pattern in PATTERNS:
            da = wr.retrieve_overshoot_variable(
                model=model, forcing=pattern, simulation=scenario, variable=variable
            ).read()
            da = (
                da.where(da.time.dt.year.isin(years_to_plot), drop=True)
                .groupby("time.year")
                .mean()
            )
            data.append(da.expand_dims(scenario=[scenario], pattern=[pattern]))
    return xr.combine_by_coords(data)


def load_carbon():
    da_dict = {}
    for model in tqdm.tqdm(wr.models, desc="Loading land carbon"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        try:
            da = sum(
                [
                    load_variable_from_model(model, pool)
                    for pool in wr.land_carbon_variables(model)
                ]
            )
            tqdm.tqdm.write("    Success :)")
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue

        da_dict[model] = da


def regrid(das: dict[str, xr.DataArray], resolution: float = 1.5) -> xr.DataArray:
    lat = np.arange(-89.5, 90, resolution)
    lon = np.arange(-179.5, 180, resolution)

    return xr.concat(
        [da.interp(lat=lat, lon=lon) for da in das.values()],
        dim="model",
        coords="minimal",
        compat="override",
    ).assign_coords(model=list(das.keys()))


if __name__ == "__main__":
    carbon_dict = load_carbon()
    da = regrid(carbon_dict)
