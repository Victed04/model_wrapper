import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
import plotly.graph_objects as go
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Simulator import Simulator

eps = MODEL_FACTORY.create(type="lilipace_eps")
eps.load(version="1_2_0")
eps.solver_step_size = 0.1

# Create simulator object and load mission from CSV file
sim = Simulator(model=eps)
sim.load_mission(source="../tests/flightpath_lilipace.csv",
                 time_column="# time")

# Custom modification of "power_elec_demand" column
sim.input["power_elec_demand"] = sim.input["power_elec_demand"] * 1000.0

# fmt: off
# Add Bat_fail_status column
def define_bat_fail_status(t):
    fail_status = 0
    if t > 3 * 60 and t < 5 * 60:
        fail_status = 1
    if t > 3.5 * 60 and t < 4 * 60:
        fail_status = 3
    if t > 4.5 * 60 and t < 5.2 * 60:
        fail_status = 2

    return fail_status

sim.input["Bat_fail_status"] = sim.input["# time"].apply(
    define_bat_fail_status)
sim.input["delta_t_in_s"] =                         eps.solver_step_size
sim.input["Flight_Phase"] =                         2
sim.input["Ground_trigger"] =                       0
sim.input["temperature"] =                          25.0 + 273.15
# fmt: on

# Initialize the model
# NOTE: The init() function has to be called explicitly after setting
#       root level inputs, as it takes care of initializing the model properly.
#       See also "LD0003181 - EPS MODEL INTEGRATION IN LILIPACE" for details
initial_settings = {
    "initial_state_of_charge":              0.92,
    "initial_cell_temperature_in_kelvi":    20.0 + 273.15,
    "initial_BB_temperature":               20.0 + 273.15,
    "initial_Jumper_temperature":           20.0 + 273.15,
    "SoH_Q":                                0.9,
    "SoH_I":                                1.2,
    "num_new_packs":                        5,
    "cell":                                 1,
    "cooling_enabled":                      1
}
eps.set_settings(json_input=initial_settings)
eps.update_library()
eps.init()

# Set mission input and output variables
# NOTE: The dictionaries specify a mapping between the source column names and the library variable names
# fmt: off
inputs = {
    "delta_t_in_s":                     "delta_t_in_s",
    "power_elec_demand":                "power_in_W",
    "temperature":                      "ambient_temperature_in_K",
    "Bat_fail_status":                  "Bat_fail_status",
    "Flight_Phase":                     "Flight_Phase",
    "Ground_trigger":                   "Ground_trigger"
}
outputs = {
    "Voltage_in_V":                     "Votlage_in_V",
    "state_of_charge":                  "state_of_charge",
    "Pack_Voltage_in_V":                "Pack_Voltage_in_V"
}
# fmt: on
sim.set_mission_variables(input_vars=inputs, output_vars=outputs)

# Plot input values
for col in sim.input.columns:
    if col not in inputs:
        continue
    fig = go.Figure(data=go.Scatter(
        x=sim.input["# time"], y=sim.input[col], mode="lines"))
    fig.write_image(f"{col}.png")

# Run the simulation
sim.run()

# Plot simulation results
figures = sim.plot_results()

for name, figure in zip(outputs, figures):
    figure.write_image(f"{name}.png")
