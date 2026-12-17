import functools
from pathlib import Path

import xarray as xr

FORCING_DIR = Path("additional_data/forcing")
FONT_SCALE = 1.25


OVERSHOOT_SCENARIOS = ["vl", "l", "ml", "hl"]
REVERSIBILITY_SCENARIOS = ["l", "hl", "hl_ctap"]
LAND_SINK_MEAN_PERIOD = 21
PATTERNS = ["ukesm", "gfdl", "ipsl"]

OVERSHOOT_SCENARIO_ORDER = ["VL", "L", "ML", "HL"]
REVERSIBILITY_SCENARIO_ORDER = ["L", "HL", "HL-CTAP"]
MODEL_ORDER = [
    "CLM",
    "EDv3",
    "JSBACH",
    "JULES",
    "LPJ_EOSIM",
    "LPX_Bern",
    "TEM",
    "VISIT_UT",
]
PRETTY_PRINTED_SCENARIO_NAMES = {
    "vl": "VL",
    "l": "L",
    "ml": "ML",
    "hl": "HL",
    "hl_ctap": "HL-CTAP",
}


@functools.cache
def year_of_peak(scenario: str) -> int:
    forcing = (
        xr.open_dataarray(FORCING_DIR / "WIEMIP_GMT_sampled_V0.nc")
        .to_dataframe(name="GMT")
        .reset_index()
        .assign(scenario=lambda x: x["scenario"].str.lower().str.replace("-", "_"))
    )
    return forcing.at[forcing.query("scenario == @scenario").GMT.idxmax(), "year"]
