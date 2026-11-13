import seaborn as sns
from matplotlib.lines import Line2D

from constants import (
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
        nbp[(nbp["years_after_peak"] > 0) & (nbp["land_sink"] < 0)]
        .groupby(["model", "scenario", "pattern"], as_index=False)["years_after_peak"]
        .min()
    )

    plot_df = transition_times.copy().rename(
        columns={"pattern": "Pattern", "model": "Model", "scenario": "Scenario"}
    )
    plot_df.Scenario = plot_df.Scenario.map(PRETTY_PRINTED_SCENARIO_NAMES)
    plot_df.Pattern = plot_df.Pattern.map(lambda s: s.upper())

    sns.set_context("paper", font_scale=2)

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

    g.set_axis_labels("Years from peak to sink to sink-source transition", "Scenario")
    g.savefig("figures/sink_to_source_time.pdf")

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
        "Years from peak to sink to sink-source transition", "Proportion of Simulations"
    )
    g.savefig("figures/sink_to_source_ecdf.pdf")
