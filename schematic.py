import matplotlib.pyplot as plt
import numpy as np
import scipy
import seaborn as sns

from constants import FONT_SCALE


def forcing(t, beta, mu0, mu1, Tfinal):
    mu = mu0 + mu1 * t
    gamma = beta - mu0 * Tfinal
    return gamma * t - (1 - np.exp(-mu * t)) * (gamma * t - Tfinal)


def f(t, y, tau, beta, mu0, mu1, Tfinal):
    return forcing(t, beta, mu0, mu1, Tfinal) - y / tau


if __name__ == "__main__":
    sns.set_context("paper", font_scale=FONT_SCALE)
    c1, c2 = sns.color_palette("deep")[:2]
    LW = 3.5

    times = np.linspace(0, 300, 1000)
    p1 = forcing(times, 0.05, 0.0012, 0.0001, 1.5)
    p2 = forcing(times, 0.05, 0.03, 0.0, 1.5)

    sol1 = scipy.integrate.solve_ivp(
        f, (0.0, 300.0), [0.0], args=(75.0, 0.05, 0.0012, 0.0001, 1.5), t_eval=times
    )
    sol2 = scipy.integrate.solve_ivp(
        f, (0.0, 300.0), [0.0], args=(75.0, 0.05, 0.03, 0.0, 1.5), t_eval=times
    )

    fig, (ax1, ax2) = plt.subplots(
        ncols=2, nrows=1, figsize=(14, 4), constrained_layout=True
    )
    ax1.plot(times, p1, color=c1, linewidth=LW)
    ax1.plot(times, p2, color=c2, linewidth=LW)
    ax1.axhline(1.5, linestyle="--", color="grey", linewidth=LW * 0.6)

    ax2.plot(sol1.t, sol1.y[0], color=c1, linewidth=LW)
    ax2.plot(sol2.t, sol2.y[0], color=c2, linewidth=LW)

    fig.supxlabel("Time")
    ax1.set_ylabel("Climate")
    ax2.set_ylabel("Response")

    for ax in [ax1, ax2]:
        sns.despine(ax=ax)
        ax.set_xticks([])
        ax.set_yticks([])

    Tfinal = 1.5
    peak_level = 0.97 * p1.max()  # "peak" = within 3% of the maximum
    x_over = times[np.argmax(p1 > Tfinal)]  # forcing first exceeds the target
    peak_idx = np.where(p1 >= peak_level)[0]
    x_peak0, x_peak1 = times[peak_idx[0]], times[peak_idx[-1]]
    x_end = times[-1]

    phases = [
        ("Exceedance", x_over, x_peak0),
        ("Peak", x_peak0, x_peak1),
        ("Decline", x_peak1, x_end),
    ]

    # x in data coordinates, y in axes coordinates
    trans = ax1.get_xaxis_transform()
    y_bar, y_txt = 1.04, 1.07

    for label, xa, xb in phases:
        ax1.annotate(
            "",
            xy=(xa, y_bar),
            xytext=(xb, y_bar),
            xycoords=trans,
            arrowprops={
                "arrowstyle": "<->",
                "color": "black",
                "lw": LW * 0.5,
                "shrinkA": 0,
                "shrinkB": 0,
            },
            annotation_clip=False,
        )
        ax1.text(
            (xa + xb) / 2,
            y_txt,
            label,
            transform=trans,
            ha="center",
            va="bottom",
            clip_on=False,
            fontsize="small",
        )

    y1, y2 = sol1.y[0], sol2.y[0]

    def gap_arrow(ax, x, label):
        """Double-headed vertical arrow between the two response curves at time x."""
        i = np.argmin(np.abs(sol1.t - x))
        xa = sol1.t[i]
        ya, yb = y1[i], y2[i]
        ax.annotate(
            "",
            xy=(xa, ya),
            xytext=(xa, yb),
            arrowprops={
                "arrowstyle": "<->",
                "color": "black",
                "lw": LW * 0.5,
                "shrinkA": 0,
                "shrinkB": 0,
            },
        )
        ax.text(
            xa + 4,
            (ya + yb) / 2,
            label,
            ha="left",
            va="center",
            bbox={"facecolor": "none", "edgecolor": "none", "pad": 1.5},
        )
        return xa

    t_end = sol1.t[-1]

    t0, t1 = 0.75 * t_end, 0.95 * t_end

    for ax in [ax1, ax2]:
        xt = ax.get_xaxis_transform()  # x in data coords, y in axes coords
        for x, label in [(t0, r"$t_0$"), (t1, r"$t_1$")]:
            ax.text(x, -0.03, label, transform=xt, ha="center", va="top")

    gap_arrow(ax2, t0, r"$\Delta_0$")
    gap_arrow(ax2, t1, r"$\Delta_1$")

    plt.savefig("figures/schematic.pdf")
