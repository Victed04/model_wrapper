import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Sweep import Sweep
import numpy as np

# Create VAM object
vam = MODEL_FACTORY.create(type="vam")

print(
    f"Available VAM model versions: {vam.get_model_versions()}")

# Load specific model version
vam.load(version="tag_3_3_2")

# Set initial model settings and update matlab model
settings = {
    "airspeed": 5.0,
    "cmu": 10.71,
    "VAM_values_in.rho_UNIT_kg_d_m3": 1.225,
    "useInput_euler_angles" : True, 
    "yaw_UNIT_deg" : 10., 
    "roll_UNIT_deg" : 0., 
    "pitch_UNIT_deg" : 0., # will be overwritte by the sweep.
    "VAM_values_in.servo_position_UNIT_deg": 70.0
}
vam.set_settings(json_input=settings)
vam.update_library()

# Define sweep parameters and run model sweep
# Sweep results are returned as a pandas dataframe

# Run multi sweep
sweep = {
    'pitch_UNIT_deg' : {"min": -170.0, "max": 170.0, "step": 1.0},
    "VAM_values_in.servo_position_UNIT_deg": {"min": 50.0, "max": 110.0, "step": 20.0}
}

out_vars = ["VAM_log.C_aero_log.C_ac_UNIT_none.C_D_surface_UNIT_none",
            "VAM_log.C_aero_log.C_ac_UNIT_none.C_Y_surface_UNIT_none",
            "VAM_log.C_aero_log.C_ac_UNIT_none.C_L_surface_UNIT_none",
            "VAM_log.C_aero_log.C_ac_UNIT_none.C_Mx_surface_UNIT_none",
            "VAM_log.C_aero_log.C_ac_UNIT_none.C_My_surface_UNIT_none",
            "VAM_log.C_aero_log.C_ac_UNIT_none.C_Mz_surface_UNIT_none"]

dataframe = Sweep.run_sweeps(model=vam, sweep_settings=sweep,
                             output_vars=out_vars)

# Plot forces and moments over AoA
figures = Sweep.plot_sweeps(model=vam, sweep_results=dataframe, xvar="pitch_UNIT_deg",
                            yvars=out_vars, legend_prefix="",
                            title="", component=0, ncomponents=vam.ncomponents, sweep_settings=sweep)


for name, figure in zip(out_vars, figures):
    figure.write_image(f"{name}_euler.png")
