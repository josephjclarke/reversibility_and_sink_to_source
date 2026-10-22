import wiemip_registry as wr
from constants import REVERSIBILITY_SCENARIOS, PATTERNS
import tqdm
import pandas as pd

def load_N2O_model(model: str) -> pd.DataFrame:
    df = []
    for scenario in REVERSIBILITY_SCENARIOS:
        for pattern in PATTERNS:
            da = (
                wr.retrieve_overshoot_variable(
                    model=model,
                    forcing=pattern,
                    simulation=scenario,
                    variable="fN2O",
                )
                .latitudinal_sum()
                .to_frame()
                .resample("YE")
                .mean()
                .query("time >= 2024 and time <= 2300")
                .assign(model=model, scenario=scenario, pattern=pattern)
            )
            df.append(da)
    return pd.concat(df)

def load_N2O() -> pd.DataFrame:
    dfn = []
    for model in tqdm.tqdm(wr.models, desc=f"Loading Global N2O Flux"):
        if model == "DVM_DOS_TEM":
            tqdm.tqdm.write(f"Skipping {model} as it is not global")
            continue
        try:
            tqdm.tqdm.write(f"Loading {model}...")
            data = load_N2O_model(model)
            tqdm.tqdm.write(f"     Success")
            dfn.append(data)
        except (NotImplementedError, ValueError, FileNotFoundError):
            tqdm.tqdm.write(f"     Failed")
            continue
    return pd.concat(dfn).reset_index()

if __name__ == "__main__":
    df = load_N2O()
    df.to_csv("non_co2_data/fN2O.csv", index=False)