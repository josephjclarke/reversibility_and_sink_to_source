import pandas as pd
import seaborn as sns
import xarray as xr

from constants import FONT_SCALE, FORCING_DIR

SCENARIOS_TO_PLOT = ["Historical", "VL", "L", "ML", "HL", "HL-CTAP"]

hue_order = [
    "L",
    "HL",
    "HL-CTAP",
    "Historical",
    "ML",
    "VL",
]


def separate_historical(df: pd.DataFrame) -> pd.DataFrame:
    historical = df[(df["scenario"] == "L") & df["year"].between(1750, 2024)].copy()
    historical["scenario"] = "Historical"
    df = df[~df["year"].between(1750, 2024)]
    return pd.concat([df, historical], ignore_index=True)


df_T = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
    .to_dataframe("tas_anomaly")
    .reset_index()
)


df_co2 = (
    xr.open_dataarray(FORCING_DIR / "WIEMIP_CO2_V1.nc")
    .to_dataframe("co2")
    .reset_index()
)

df = df_T.merge(df_co2, on=["year", "scenario"], how="inner").melt(
    id_vars=["year", "scenario"]
)

df = separate_historical(df)
df.loc[df["scenario"] == "HL-CF", "scenario"] = "HL-CTAP"

titles = {
    "tas_anomaly": "Temperature anomaly (K)",
    "co2": r"CO$_2$ (ppmv)",
}

sns.set_context("paper", font_scale=FONT_SCALE)

g = sns.relplot(
    df.query("scenario in @SCENARIOS_TO_PLOT").replace(titles),
    x="year",
    y="value",
    col="variable",
    hue="scenario",
    kind="line",
    facet_kws={"sharey": False},
    col_order=[titles["co2"], titles["tas_anomaly"]],
    palette="deep",
    hue_order=hue_order,
)
g.set_axis_labels(x_var="Year", y_var="").set_titles("{col_name}").legend.set_title(
    "Scenario"
)
g.savefig("figures/co2_and_temperature_forcing.pdf")

print("Forcing peak data:")
print(
    df.query("variable == 'tas_anomaly' and year <= 2300")
    .loc[lambda x: x.groupby("scenario")["value"].idxmax()][
        ["scenario", "year", "value"]
    ]
    .sort_values("scenario")
)
