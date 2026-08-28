import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Sweep import Sweep

# Create Flap Internal Aero model object
flap_internal_aero = MODEL_FACTORY.create(type="flap_internal_aero")

# Load specific model version
flap_internal_aero.load(version="7_1_0_S")

# Set initial model settings and update matlab model
settings = {
    "g": 9.81,
    "airspeed": 63.3,
    "Delta_T_ISA": 0.0,
    "pressure_altitude": 3048,
    "mtow": 3175,
    "rpm": 10000,
    "van_angle": 0
}
flap_internal_aero.set_settings(json_input=settings)
flap_internal_aero.update_library()

# Define sweep parameters and run model sweep
# Sweep results are returned as a pandas dataframe

# Run single sweep
sweep = {
    "rpm": {"min": 0, "max": 12000, "step": 1000}
}

dataframe = Sweep.run_sweeps(model=flap_internal_aero, sweep_settings=sweep,
                             output_vars=["massflow"])

# Plot massflow over rpm
figures = Sweep.plot_sweeps(model=flap_internal_aero, sweep_results=dataframe, xvar="rpm",
                            yvars=["massflow"], legend_prefix="engine: ",
                            title="Massflow over RPM", component=0, ncomponents=flap_internal_aero.ncomponents, sweep_settings=sweep)


figures[0].write_image("massflow_single.png")

# Run multi sweep
sweep2 = {
    "rpm": {"min": 0, "max": 12000, "step": 1000},
    "van_angle": [0, 1, 2, 3, 4, 5]
}

dataframe2 = Sweep.run_sweeps(model=flap_internal_aero, sweep_settings=sweep2,
                              output_vars=["massflow"])

# Plot massflow over rpm
figures2 = Sweep.plot_sweeps(model=flap_internal_aero, sweep_results=dataframe2, xvar="rpm",
                             yvars=["massflow"], legend_prefix="engine: ",
                             title="Massflow over RPM", component=0, ncomponents=flap_internal_aero.ncomponents, sweep_settings=sweep2)


figures2[0].write_image("massflow_multi.png")
