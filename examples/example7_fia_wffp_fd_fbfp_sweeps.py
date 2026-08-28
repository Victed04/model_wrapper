from model_wrapper.Sweep import Sweep
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))

############################################################################################################
# Example for running a sweep on flap_internal_aero and comparing results against WFFP, FLAP_DECK and FBFP
############################################################################################################

# Run sweep on flap_internal_aero
flap_internal_aero = MODEL_FACTORY.create(type="flap_internal_aero")
flap_internal_aero.load(version="7_1_0_S")

pressure_altitude = 0.0
Delta_T_ISA = 0.0
airspeed = 45.0
rpm = 12000.0
flap_angle = 0.0

settings = {
    "g": 9.81,
    "airspeed": airspeed,
    "Delta_T_ISA": Delta_T_ISA,
    "pressure_altitude": pressure_altitude,
    "mtow": 3175,
    "rpm": rpm,
    "van_angle": 0
}
flap_internal_aero.set_settings(json_input=settings)
flap_internal_aero.update_library()

sweep = {
    "rpm": {"min": 0, "max": 12000, "step": 100},
    "airspeed": [0, 25, 45.0, 67.5]
}

df_faero = Sweep.run_sweeps(model=flap_internal_aero, sweep_settings=sweep,
                            output_vars=["massflow"])
figures = Sweep.plot_sweeps(model=flap_internal_aero, sweep_results=df_faero, xvar="rpm",
                            yvars=["massflow"], legend_prefix="flap_internal_aero, engine: ",
                            title="Massflow over RPM", component=0, ncomponents=1, sweep_settings=sweep)

# Retrieve WFFP data at same conditions and extend plot
wffp = MODEL_FACTORY.create(type="wffp")
wffp.load(version='Mk12_v2')

filter = {
    "pressure_altitude": {"value": pressure_altitude, "absolute": 0.0},
    "Delta_T_ISA": {"value": Delta_T_ISA, "absolute": 0.0},
    "airspeed": {"value": airspeed, "relative": 0.05},
    "flap_angle": {"value": flap_angle, "absolute": 0.0},
    "rpm": {"value": rpm, "absolute": 50}
}
wffp.set_settings(json_input=filter)

df_wffp = Sweep.run_sweeps(model=wffp, sweep_settings=sweep,
                           output_vars=["massflow"])

figures = Sweep.plot_sweeps(model=wffp, figures=figures, sweep_results=df_wffp, xvar="rpm",
                            yvars=["massflow"], legend_prefix="WFFP",
                            title="Massflow over RPM", component=0, ncomponents=1,
                            sweep_settings=sweep,
                            config_idx=0)

# Add Flap Deck data at same conditions
flap_deck = MODEL_FACTORY.create(type="flap_deck")
flap_deck.load(version='Mk12_Clean_CPC_Flap_Deck_2024-03-18_00-21_T_00_Filled')
filter.update({"BDC_flag": {"value": "true"}})

flap_deck.set_settings(json_input=filter)

df_flap_deck = Sweep.run_sweeps(
    model=flap_deck, sweep_settings=sweep, output_vars=["massflow"])

figures = Sweep.plot_sweeps(model=flap_deck, figures=figures, sweep_results=df_flap_deck, xvar="rpm",
                            yvars=["massflow"], legend_prefix="FLAP_DECK",
                            title="Massflow over RPM", component=0, ncomponents=1,
                            sweep_settings=sweep,
                            config_idx=1)

# Add Flap Deck data at same conditions
fbfp = MODEL_FACTORY.create(type="fbfp")
fbfp.load(version='18')

filter = {
    "pressure_altitude": {"value": pressure_altitude, "absolute": 200.0},
    "Delta_T_ISA": {"value": Delta_T_ISA, "absolute": 20.0},
    "airspeed": {"value": airspeed, "relative": 0.05},
    "flap_angle": {"value": flap_angle, "absolute": 10.0},
    "rpm": {"value": rpm, "absolute": 50},
    "aoa": {"value": 1.5, "absolute": 5},
    "aos": {"value": 1.5, "absolute": 5},
}

fbfp.set_settings(json_input=filter)

df_fbfp = Sweep.run_sweeps(
    model=fbfp, sweep_settings=sweep, output_vars=["massflow"])

figures = Sweep.plot_sweeps(model=fbfp, figures=figures, sweep_results=df_fbfp, xvar="rpm",
                            yvars=["massflow"], legend_prefix="FBFP",
                            title="Massflow over RPM", component=0, ncomponents=1,
                            sweep_settings=sweep,
                            config_idx=2)


figures[0].write_html("massflow_comparison.html")
