import cartopy.crs as ccrs
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]
import xarray as xr

from constants import (
    FONT_SCALE,
    MODEL_ORDER,
    PATTERNS,
    REVERSIBILITY_SCENARIOS,
    year_of_peak,
)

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
        if model not in MODEL_ORDER:
            tqdm.tqdm.write(f"    Skipping {model}")
            continue
        try:
            da = sum(
                [
                    load_variable_from_model(model, pool)[pool]
                    for pool in wr.land_carbon_variables(model)
                ]
            )
            tqdm.tqdm.write("    Success :)")
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue

        da_dict[model] = da
    return da_dict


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

    diffs = da.sel(scenario="hl") - da.sel(scenario="l")
    percentage_diff = 100.0 * (diffs / da.sel(scenario="l"))
    plot_da = percentage_diff.mean("model")

    vmax = float(np.abs(plot_da).quantile(0.95))
    vmin = -vmax

    sns.set_context(
        "paper", font_scale=FONT_SCALE
    )  # even though we don't use seaborn here...

    fig, axs = plt.subplots(
        nrows=3,
        ncols=len(years_to_plot),
        figsize=(15, 9),
        subplot_kw={"projection": ccrs.PlateCarree()},
        layout="constrained",
    )

    for i, pattern in enumerate(plot_da.pattern):
        for j, year in enumerate(plot_da.year):
            ax = axs[i, j]
            plot_da.sel(pattern=pattern, year=year).plot(
                ax=ax,
                cmap="RdBu_r",
                vmin=vmin,
                vmax=vmax,
                add_colorbar=False,
            )

            ax.coastlines()
            ax.set_title(year_labels[year.item()] if i == 0 else "")
            if j == 0:
                ax.text(
                    -0.07,
                    0.5,
                    pattern.item().upper(),
                    va="center",
                    ha="right",
                    rotation="vertical",
                    rotation_mode="anchor",
                    transform=ax.transAxes,
                )
    fig.colorbar(
        axs[0, 0].collections[0],
        ax=axs.ravel().tolist(),
        label="Percentage difference HL - L Land Carbon (%)",
        extend="both",
    )

    plt.savefig("figures/hl_minus_l_map_cLand_percentage_differance.pdf")

    plot_da = diffs.mean("model")

    vmax = float(np.abs(plot_da).quantile(0.99))
    vmin = -vmax

    fig, axs = plt.subplots(
        nrows=3,
        ncols=len(years_to_plot),
        figsize=(15, 9),
        subplot_kw={"projection": ccrs.PlateCarree()},
        layout="constrained",
    )

    for i, pattern in enumerate(plot_da.pattern):
        for j, year in enumerate(plot_da.year):
            ax = axs[i, j]
            plot_da.sel(pattern=pattern, year=year).plot(
                ax=ax,
                cmap="RdBu_r",
                vmin=vmin,
                vmax=vmax,
                add_colorbar=False,
            )

            ax.coastlines()
            ax.set_title(year_labels[year.item()] if i == 0 else "")
            if j == 0:
                ax.text(
                    -0.07,
                    0.5,
                    pattern.item().upper(),
                    va="center",
                    ha="right",
                    rotation="vertical",
                    rotation_mode="anchor",
                    transform=ax.transAxes,
                )
    fig.colorbar(
        axs[0, 0].collections[0],
        ax=axs.ravel().tolist(),
        label="HL - L Land Carbon (kgC m^${-2}$)",
        extend="both",
    )

    plt.savefig("figures/hl_minus_l_map_cLand_absolute.pdf")
