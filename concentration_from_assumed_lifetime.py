import numpy as np
import pandas as pd
import seaborn as sns

CH4_LIFETIME = 11.8  # years
N2O_LIFETIME = 109.0  # years


def emissions_to_concentration(emissions: np.ndarray, lifetime: float) -> np.ndarray:
    decay = np.exp(-1 / lifetime)
    concentrations = np.zeros_like(emissions)
    for i in range(concentrations.size - 1):
        concentrations[i + 1] = concentrations[i] * decay + emissions[i] * lifetime * (
            1 - decay
        )
    return concentrations


if __name__ == "__main__":
    ch4 = pd.read_csv("non_co2_data/fCH4.csv").query("scenario != 'hist'")
    n2o = pd.read_csv("non_co2_data/fN2O.csv").query("scenario != 'hist'")

    ch4["ch4"] = ch4.groupby(["model", "scenario", "pattern"]).fch4.apply(
        lambda x: emissions_to_concentration(x, CH4_LIFETIME)
    )

    n2o["N2O"] = n2o.groupby(["model", "scenario", "pattern"]).fN2O.apply(
        lambda x: emissions_to_concentration(x, N2O_LIFETIME)
    )

