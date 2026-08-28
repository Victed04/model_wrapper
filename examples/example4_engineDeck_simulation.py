import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Simulator import Simulator

# Create Flap Aero model object and load library
engine_deck = MODEL_FACTORY.create(type="engine_deck")
engine_deck.load(version="release_1_1")

# Create simulator object and load mission from Excel file
sim = Simulator(model=engine_deck)
sim.load_mission(source="../tests/bdd_mission.xlsx",
                 time_column="time", sheet_name="03a_Cycle_short_range")

# Set mission input and output variables
# NOTE: The dictionaries specify a mapping between the source column names and the library variable names
# fmt: off
inputs = {
    "RPM__rev_min":         "rpm",
    "EAS__m_s":             "airspeed",
    "Pressure_Altitude__m": "pressure_altitude",
    "ISA_Delta__K":         "Delta_T_ISA",
    "delta_VAN__deg":       "van_angle"
}
outputs = {
    "massflow":             "massflow",
    "Ttot_5":               "Ttot_5"
}
# fmt: on
sim.set_mission_variables(input_vars=inputs, output_vars=outputs)

# Run the simulation
sim.run()

# Plot simulation results
figures = sim.plot_results()

for name, figure in zip(outputs, figures):
    figure.write_image(f"{name}.png")
