FIGDIR   := paper_figures

FIGURES  := fig01 fig02 fig03 fig04 fig05 fig06 fig07 fig08 fig09 fig10
TARGETS  := $(FIGURES:%=$(FIGDIR)/%.pdf)

SUPPLEMENT_TARGETS := \
	supplement/figures/CH4_conc_forcing_flux.pdf \
	supplement/figures/N2O_conc_forcing_flux.pdf \
	supplement/figures/CH4_conc_forcing_flux_ml_vl.pdf \
	supplement/figures/N2O_conc_forcing_flux_ml_vl.pdf \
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

SRCNAME_fig01 := schematic
SRCNAME_fig02 := co2_and_temperature_forcing
SRCNAME_fig03 := global_land_sink_vs_time
SRCNAME_fig04 := sink_to_source_time
SRCNAME_fig05 := gained_lost_carbon_relative_to_mean
SRCNAME_fig06 := global_carbon_changes
SRCNAME_fig07 := carbon_vs_latitude
SRCNAME_fig08 := hl_minus_l_map_cLand_absolute

SCRIPT_fig01 := schematic.py
SCRIPT_fig02 := forcing.py
SCRIPT_fig03 := global_land_sink.py
SCRIPT_fig04 := time_of_transition.py
SCRIPT_fig05 := cLand_before_and_after_peak.py
SCRIPT_fig06 := global_land_carbon_pools.py
SCRIPT_fig07 := carbon_latitude.py
SCRIPT_fig08 := map_of_changes_in_land_carbon.py

.PHONY: all
all: $(TARGETS) $(SUPPLEMENT_TARGETS)

.PHONY: supplement-figures
supplement-figures: $(SUPPLEMENT_TARGETS)

.PHONY: clean
clean:
	rm -f $(TARGETS) $(FIGURE_SOURCE_TARGETS) $(SUPPLEMENT_TARGETS) \
		non_co2_data/fCH4.csv non_co2_data/fN2O.csv \
		supplement/non_co2_data/fCH4.csv supplement/non_co2_data/fN2O.csv

$(FIGDIR)/fig02.pdf: additional_data/forcing/WIEMIP_CO2_V1.nc additional_data/forcing/WIEMIP_GMT_sampled_V0.nc
non_co2_data/fCH4.csv: ch4_fluxes.py $(COMMON_DEPS)
	python $<

non_co2_data/fN2O.csv: n2o_fluxes.py $(COMMON_DEPS)
	python $<

CONCENTRATION_OUTPUTS := \
	$(FIGDIR)/fig09.pdf \
	$(FIGDIR)/fig10.pdf \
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
	cp figures/CH4_conc_forcing_flux.pdf $(FIGDIR)/fig09.pdf
	cp figures/N2O_conc_forcing_flux.pdf $(FIGDIR)/fig10.pdf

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
