FIGDIR   := paper_figures

FIGURES  := co2_and_temperature_forcing global_land_sink_vs_time \
            gained_lost_carbon_relative_to_mean sink_to_source_time \
            global_carbon_changes carbon_vs_latitude \
            hl_minus_l_map_cLand_absolute CH4_flux_conc_forcing \
            N2O_flux_conc_forcing \
            schematic
TARGETS  := $(FIGURES:%=$(FIGDIR)/%.pdf)

SUPPLEMENT_TARGETS := \
	supplement/figures/CH4_conc_forcing_flux.pdf \
	supplement/figures/N2O_conc_forcing_flux.pdf \
	supplement/figures/CH4_conc_forcing_flux_ml_vl.pdf \
	supplement/figures/N2O_conc_forcing_flux_ml_vl.pdf \
	supplement/figures/ch4_flux_vs_T.pdf \
	supplement/figures/rolling_ch4_flux_vs_T_errorbar.pdf \
	supplement/figures/rolling_ch4_flux_vs_time.pdf \
	supplement/figures/rolling_ch4_flux_vs_T.pdf \
	supplement/figures/n2o_flux_vs_T.pdf \
	supplement/figures/rolling_n2o_flux_vs_T_with_errorbar.pdf \
	supplement/figures/rolling_n2o_flux_vs_time.pdf \
	supplement/figures/rolling_n2o_flux_vs_T.pdf \
	supplement/figures/global_land_sink_vs_time_other_models.pdf \
	supplement/figures/gained_lost_carbon.pdf \
	supplement/figures/gained_lost_carbon_relative_to_mean.pdf

FIGURE_SOURCE_TARGETS := \
	figures/co2_and_temperature_forcing.pdf \
	figures/global_land_sink_vs_time.pdf \
	figures/gained_lost_carbon_relative_to_mean.pdf \
	figures/sink_to_source_time.pdf \
	figures/global_carbon_changes.pdf \
	figures/carbon_vs_latitude.pdf \
	figures/hl_minus_l_map_cLand_absolute.pdf \
	figures/CH4_conc_forcing_flux.pdf \
	figures/N2O_conc_forcing_flux.pdf \
	figures/CH4_conc_forcing_flux_all_scenarios.pdf \
	figures/N2O_conc_forcing_flux_all_scenarios.pdf \
	figures/gained_lost_carbon.pdf \
    figures/schematic.pdf

COMMON_DEPS := constants.py

SCRIPT_co2_and_temperature_forcing         := forcing.py
SCRIPT_global_land_sink_vs_time            := global_land_sink.py
SCRIPT_gained_lost_carbon_relative_to_mean := cLand_before_and_after_peak.py
SCRIPT_sink_to_source_time                 := time_of_transition.py
SCRIPT_global_carbon_changes               := global_land_carbon_pools.py
SCRIPT_carbon_vs_latitude                  := carbon_latitude.py
SCRIPT_hl_minus_l_map_cLand_absolute       := map_of_changes_in_land_carbon.py
SCRIPT_schematic                           := schematic.py

.PHONY: all
all: $(TARGETS) $(SUPPLEMENT_TARGETS)

.PHONY: supplement-figures
supplement-figures: $(SUPPLEMENT_TARGETS)

.PHONY: clean
clean:
	rm -f $(TARGETS) $(FIGURE_SOURCE_TARGETS) $(SUPPLEMENT_TARGETS) \
		non_co2_data/fCH4.csv non_co2_data/fN2O.csv \
		supplement/non_co2_data/fCH4.csv supplement/non_co2_data/fN2O.csv

$(FIGDIR)/co2_and_temperature.pdf:   additional_data/forcing/WIEMIP_CO2_V1.nc additional_data/forcing/WIEMIP_GMT_sampled_V0.nc
non_co2_data/fCH4.csv: ch4_fluxes.py $(COMMON_DEPS)
	python $<

non_co2_data/fN2O.csv: n2o_fluxes.py $(COMMON_DEPS)
	python $<

CONCENTRATION_OUTPUTS := \
	$(FIGDIR)/CH4_flux_conc_forcing.pdf \
	$(FIGDIR)/N2O_flux_conc_forcing.pdf \
	figures/CH4_conc_forcing_flux.pdf \
	figures/N2O_conc_forcing_flux.pdf \
	figures/CH4_conc_forcing_flux_all_scenarios.pdf \
	figures/N2O_conc_forcing_flux_all_scenarios.pdf \
	supplement/figures/CH4_conc_forcing_flux_ml_vl.pdf \
	supplement/figures/N2O_conc_forcing_flux_ml_vl.pdf

$(CONCENTRATION_OUTPUTS) &: compute_concentrations.py $(COMMON_DEPS) \
		non_co2_data/fCH4.csv non_co2_data/fN2O.csv \
		additional_data/forcing/emissions_1750-2500_WIEMIP_v1.6.0.csv \
		additional_data/forcing/WIEMIP_GMT_sampled_V0.nc \
		additional_data/configs_ensemble.csv
	mkdir -p $(FIGDIR) figures supplement/figures
	python $<
	cp figures/CH4_conc_forcing_flux.pdf $(FIGDIR)/CH4_flux_conc_forcing.pdf
	cp figures/N2O_conc_forcing_flux.pdf $(FIGDIR)/N2O_flux_conc_forcing.pdf

SUPPLEMENT_CH4_OUTPUTS := \
	supplement/non_co2_data/fCH4.csv \
	supplement/figures/ch4_flux_vs_T.pdf \
	supplement/figures/rolling_ch4_flux_vs_T_errorbar.pdf \
	supplement/figures/rolling_ch4_flux_vs_time.pdf \
	supplement/figures/rolling_ch4_flux_vs_T.pdf

SUPPLEMENT_N2O_OUTPUTS := \
	supplement/non_co2_data/fN2O.csv \
	supplement/figures/n2o_flux_vs_T.pdf \
	supplement/figures/rolling_n2o_flux_vs_T_with_errorbar.pdf \
	supplement/figures/rolling_n2o_flux_vs_time.pdf \
	supplement/figures/rolling_n2o_flux_vs_T.pdf

$(SUPPLEMENT_CH4_OUTPUTS) &: supplement/ch4_fluxes_other.py compute_concentrations.py $(COMMON_DEPS) \
		additional_data/forcing/WIEMIP_GMT_sampled_V0.nc
	mkdir -p supplement/figures supplement/non_co2_data
	python -m supplement.ch4_fluxes_other

$(SUPPLEMENT_N2O_OUTPUTS) &: supplement/n2o_fluxes_other.py compute_concentrations.py $(COMMON_DEPS) \
		additional_data/forcing/WIEMIP_GMT_sampled_V0.nc
	mkdir -p supplement/figures supplement/non_co2_data
	python -m supplement.n2o_fluxes_other

supplement/figures/CH4_conc_forcing_flux.pdf \
supplement/figures/N2O_conc_forcing_flux.pdf &: \
		supplement/compute_concentrations_other.py $(COMMON_DEPS) \
		$(SUPPLEMENT_CH4_OUTPUTS) $(SUPPLEMENT_N2O_OUTPUTS) \
		additional_data/forcing/emissions_1750-2500_WIEMIP_v1.6.0.csv \
		additional_data/forcing/WIEMIP_GMT_sampled_V0.nc \
		additional_data/configs_ensemble.csv
	mkdir -p supplement/figures
	python -m supplement.compute_concentrations_other

supplement/figures/global_land_sink_vs_time_other_models.pdf &: \
		supplement/global_land_sink_other_models.py $(COMMON_DEPS)
	mkdir -p supplement/figures
	python -m supplement.global_land_sink_other_models

supplement/figures/gained_lost_carbon.pdf \
supplement/figures/gained_lost_carbon_relative_to_mean.pdf &: \
		supplement/cLand_before_and_after_peak_all.py $(COMMON_DEPS)
	mkdir -p figures supplement/figures
	python -m supplement.cLand_before_and_after_peak_all

.SECONDEXPANSION:

$(FIGDIR)/%.pdf: $$(SCRIPT_%) $(COMMON_DEPS)
	python $<
	mkdir -p $(FIGDIR)
	cp figures/$(or $(SRCNAME_$*),$*).pdf $@
