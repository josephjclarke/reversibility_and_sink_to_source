import pandas as pd
import seaborn as sns
from matplotlib.lines import Line2D

from constants import (
    FONT_SCALE,
    MODEL_ORDER,
    OVERSHOOT_SCENARIO_ORDER,
    PRETTY_PRINTED_SCENARIO_NAMES,
    year_of_peak,
)
from global_land_sink import compute_land_sink, load_nbp

if __name__ == "__main__":
    nbp = load_nbp()
    nbp["land_sink"] = compute_land_sink(nbp.groupby(["model", "scenario", "pattern"]))
    nbp["year"] = nbp.time.dt.year
    nbp["peak_year"] = nbp.scenario.map(year_of_peak)
    nbp["years_after_peak"] = nbp.year - nbp.peak_year

    transition_times = (
        nbp.groupby(["model", "scenario", "years_after_peak"], as_index=False)[
            "land_sink"
        ]
        .mean()
        .sort_values("years_after_peak")
        .assign(
            sign_change=lambda df: (
                df["land_sink"].lt(0)
                != df.groupby(["model", "scenario"])["land_sink"].shift().lt(0)
            )
        )
        .query("sign_change")
        .groupby(["model", "scenario"], as_index=False)["years_after_peak"]
        .first()
    )

    wiemip_mean = (
        transition_times.groupby("scenario", as_index=False)["years_after_peak"]
        .mean()
        .assign(model="WIEMIP mean")
    )
    print(wiemip_mean)

    transition_times = pd.concat([transition_times, wiemip_mean], ignore_index=True)

    plot_df = transition_times.copy().rename(
        columns={"model": "Model", "scenario": "Scenario"}
    )
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)

    sns.set_context("paper", font_scale=FONT_SCALE)

    palette = dict(
        zip(MODEL_ORDER, sns.color_palette("deep", n_colors=len(MODEL_ORDER)))
    )
    palette["WIEMIP mean"] = "black"

    g = sns.catplot(
        data=plot_df,
        x="Scenario",
        y="years_after_peak",
        hue="Model",
        kind="bar",
        palette=palette,
        order=OVERSHOOT_SCENARIO_ORDER,
        hue_order=MODEL_ORDER + ["WIEMIP mean"],
        height=6,
        aspect=2,
    )
    wiemip_mean_bars = next(
        container
        for container in g.ax.containers
        if container.get_label() == "WIEMIP mean"
    )
    for bar in wiemip_mean_bars:
        bar.set_x(bar.get_x() + bar.get_width() * 0.2)

    g.set_axis_labels("Scenario", "Years from peak to sink-to-source transition")
    g.savefig("figures/sink_to_source_time.pdf")

    g = sns.catplot(
        data=plot_df,
        x="years_after_peak",
        y="Scenario",
        order=OVERSHOOT_SCENARIO_ORDER[::-1],
        hue="Model",
        hue_order=MODEL_ORDER,
        palette="deep",
    )
    sns.pointplot(
        data=plot_df,
        x="years_after_peak",
        y="Scenario",
        order=OVERSHOOT_SCENARIO_ORDER[::-1],
        estimator="mean",
        color="black",
        ax=g.ax,
        legend=False,
        linestyles="",
    )

    legend_data = dict(g._legend_data)
    legend_data["WIEMIP Mean"] = Line2D([], [], color="black", marker="o")
    g._legend.remove()
    g.add_legend(legend_data=legend_data, title="Model")

    g.set_axis_labels("Years from peak to sink-to-source transition", "Scenario")
    g.savefig("figures/sink_to_source_time_points.pdf")

    g = sns.displot(
        data=plot_df,
        x="years_after_peak",
        hue="Scenario",
        hue_order=OVERSHOOT_SCENARIO_ORDER,
        palette="deep",
        kind="ecdf",
        rug=True,
        stat="proportion",
    )
    g.set_axis_labels(
        "Years from peak to sink-to-source transition", "Proportion of Simulations"
    )
    g.savefig("figures/sink_to_source_ecdf.pdf")
