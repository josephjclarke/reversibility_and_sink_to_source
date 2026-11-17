mkdir -p figures
python forcing.py
python global_land_sink.py
python global_land_carbon_pools.py
python carbon_latitude.py
python map_of_changes_in_land_carbon.py
python cLand_before_and_after_peak.py
python time_of_transition.py

python ch4_fluxes.py
python ch4_concentration.py
python n2o_fluxes.py
python n2o_concentration.py
python compute_concentrations.py
