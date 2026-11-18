FIGDIR   := paper_figures

# Names as they appear in paper_figures/
FIGURES  := co2_and_temperature global_land_sink_vs_time \
            gained_lost_carbon_relative_to_VL sink_to_source_time \
            global_carbon_changes carbon_vs_latitude \
            hl_minus_l_map_cLand_absolute CH4_flux_conc_forcing \
            N2O_flux_conc_forcing
TARGETS  := $(FIGURES:%=$(FIGDIR)/%.pdf)

# ---- Dependencies shared by everything ----
OUTPUT_DIR    := $(HOME)/wiemip/overshoot/output
OUTPUT_FILES  := $(shell find $(OUTPUT_DIR) -type f 2>/dev/null)

REGISTRY_PATH := $(shell python -c "import os, wiemip_registry as m; f = m.__file__; print(os.path.dirname(f) if os.path.basename(f) == '__init__.py' else f)")
REGISTRY_FILES := $(shell find $(REGISTRY_PATH) -type f -name '*.py' 2>/dev/null)

COMMON_DEPS := constants.py $(OUTPUT_FILES) $(REGISTRY_FILES)

# ---- Which script produces which figure ----
SCRIPT_co2_and_temperature               := forcing.py
SCRIPT_global_land_sink_vs_time          := global_land_sink.py
SCRIPT_gained_lost_carbon_relative_to_VL := cLand_before_and_after_peak.py
SCRIPT_sink_to_source_time               := time_of_transition.py
SCRIPT_global_carbon_changes             := global_land_carbon_pools.py
SCRIPT_carbon_vs_latitude                := carbon_latitude.py
SCRIPT_hl_minus_l_map_cLand_absolute     := map_of_changes_in_land_carbon.py
SCRIPT_CH4_flux_conc_forcing             := compute_concentrations.py
SCRIPT_N2O_flux_conc_forcing             := compute_concentrations.py

# ---- Figures whose filename in figures/ differs from the paper_figures name ----
# (anything not listed here keeps the same name)
SRCNAME_CH4_flux_conc_forcing := CH4_conc_forcing_flux
SRCNAME_N2O_flux_conc_forcing := N2O_conc_forcing_flux

.PHONY: all
all: $(TARGETS)

# ---- Extra (non-script) dependencies ----
$(FIGDIR)/co2_and_temperature.pdf:   additional_data/forcing/WIEMIP_CO2_V1.nc additional_data/forcing/WIEMIP_GMT_sampled_V0.nc
$(FIGDIR)/CH4_flux_conc_forcing.pdf: non_co2_data/fCH4.csv
$(FIGDIR)/N2O_flux_conc_forcing.pdf: non_co2_data/fN2O.csv

non_co2_data/fCH4.csv: ch4_fluxes.py $(COMMON_DEPS)
	python $<

non_co2_data/fN2O.csv: n2o_fluxes.py $(COMMON_DEPS)
	python $<

# ---- Generic rule: run the script, then copy the figure into paper_figures ----
.SECONDEXPANSION:

$(FIGDIR)/%.pdf: $$(SCRIPT_%) $(COMMON_DEPS)
	python $<
	mkdir -p $(FIGDIR)
	cp figures/$(or $(SRCNAME_$*),$*).pdf $@
