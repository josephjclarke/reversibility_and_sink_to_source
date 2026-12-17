import pandas as pd
import seaborn as sns
import tqdm
import wiemip_registry as wr  # pyright: ignore[reportMissingImports]
from matplotlib.lines import Line2D

from constants import (
    FONT_SCALE,
    LAND_SINK_MEAN_PERIOD,
    MODEL_ORDER,
    OVERSHOOT_SCENARIO_ORDER,
    OVERSHOOT_SCENARIOS,
    PATTERNS,
    PRETTY_PRINTED_SCENARIO_NAMES,
)


def load_nbp_from_model(model: str, include_hist: bool = False) -> pd.DataFrame:
    df = []
    for scenario in OVERSHOOT_SCENARIOS:
        for pattern in PATTERNS:
            data = (
                wr.retrieve_overshoot_variable(
                    model=model,
                    forcing=pattern,
                    simulation=scenario,
                    variable="nbp",
                )
                .latitudinal_sum()
                .to_frame()
                .resample("YE")
                .mean()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            if include_hist:
                hist_pattern = "stable" if model != "LPX_Bern" else "ukesm"
                hist = (
                    wr.retrieve_overshoot_variable(
                        model=model,
                        forcing=hist_pattern,
                        simulation="hist",
                        variable="nbp",
                    )
                    .latitudinal_sum()
                    .to_frame()
                    .resample("YE")
                    .mean()
                    .assign(model=model, scenario=scenario, pattern=pattern)
                )
                df.append(hist)
            df.append(data)
    return pd.concat(df)


def load_nbp(include_hist: bool = False) -> pd.DataFrame:
    nbp = []
    for model in tqdm.tqdm(wr.models, desc="NBP"):
        tqdm.tqdm.write(f"Loading model: {model}")
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"    Skipping {model} as it is not global")
            continue
        try:
            data = load_nbp_from_model(model, include_hist)
            tqdm.tqdm.write("    Success :)")
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write("    Failure :(")
            continue
        except wr.core.ProvisionalDataError:
            tqdm.tqdm.write("    This data is provisional - ignoring")
            continue
        nbp.append(data)
    return pd.concat(nbp).reset_index()


def compute_land_sink(df: pd.DataFrame) -> pd.DataFrame:
    return df["nbp"].transform(
        lambda s: s.rolling(
            window=LAND_SINK_MEAN_PERIOD, center=True, min_periods=LAND_SINK_MEAN_PERIOD
        ).mean()
    )


if __name__ == "__main__":
    nbp = load_nbp(include_hist=True)
    nbp["land_sink"] = compute_land_sink(nbp.groupby(["model", "scenario", "pattern"]))
    nbp = nbp.query("time >= 2024")

    assert set(MODEL_ORDER) == set(nbp.model), (
        "set(MODEL_ORDER) should be the same as set(nbp.model)."
        + f"In fact they are {set(MODEL_ORDER)=}, {set(nbp.model)=}"
    )

    print(
        nbp.groupby(["scenario", "model", "pattern"])["land_sink"]
        .agg(
            initial="first",
            minimum="min",
            final="last",
        )
        .groupby("scenario")
        .agg(["mean", "std"])
        .reset_index()
    )

    nbp.scenario = nbp.scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    sns.set_context("paper", font_scale=FONT_SCALE)

    g = sns.relplot(
        nbp,
        x="time",
        y="land_sink",
        hue="model",
        hue_order=MODEL_ORDER,
        palette="deep",
        col="scenario",
        col_order=OVERSHOOT_SCENARIO_ORDER,
        kind="line",
        errorbar=("pi", 100),
        col_wrap=2,
    )
    g.map_dataframe(
        sns.lineplot,
        x="time",
        y="land_sink",
        color="black",
        errorbar=None,
    )
    g.refline(y=0.0)
    g.set_titles("{col_name}")
    g.set_axis_labels("Year", "Land Sink (PgC yr$^{-1}$)")

    legend_data = dict(g._legend_data)
    legend_data["WIEMIP Mean"] = Line2D([], [], color="black")
    g._legend.remove()
    g.add_legend(legend_data=legend_data, title="Model")
    g.savefig("figures/global_land_sink_vs_time.pdf")
