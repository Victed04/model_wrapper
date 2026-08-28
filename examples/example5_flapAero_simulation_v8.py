import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Simulator import Simulator

# Create Flap Aero model object and load library
flap_aero = MODEL_FACTORY.create(type="flap_aero")
flap_aero.load(version="tags_8_1_0_S")

# Create simulator object and load mission from Excel file
sim = Simulator(model=flap_aero)
sim.load_mission(source="../tests/bdd_mission.xlsx",
                 time_column="time", sheet_name="03a_Cycle_short_range")

# Overwrite some model defaults
# fmt: off
default_settings = {
    "flap_aero_ic.flap.flap_structure.v_dc_wing_flap_interface_UNIT_V":     sim.input.iloc[0]["HV_level"],
    "flap_aero_ic.flap.flap_structure.servo_position_UNIT_deg":             sim.input.iloc[0]["flap"],
    "flap_aero_ic.flap.engine.engine_thermal.T_winding_UNIT_degC":          [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_ic.flap.engine.engine_thermal.T_magnet_UNIT_degC":           [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_ic.flap.engine.engine_thermal.T_iron_UNIT_degC":             [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_ic.flap.engine.engine_thermal.T_front_bearing_UNIT_degC":    [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_ic.flap.engine.engine_thermal.T_rear_bearing_UNIT_degC":     [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_ic.flap.engine.engine_thermal.T_ecu_UNIT_degC":              [-40+(i)*5 for i in range(flap_aero.ncomponents)],
    "flap_aero_events_in.aero.enable_CFD_installation_oei_effects":         False
}
# fmt: on
flap_aero.set_settings(json_input=default_settings)
flap_aero.update_library()

# Set mission input and output variables
# NOTE: The dictionaries specify a mapping between the source column names and the library variable names
# fmt: off
inputs = {
    "RPM__rev_min":         "flap_aero_values_in.flap.engine.engine_motor.rotor_speed_cmd_UNIT_rpm",
    "flap":                 "flap_aero_values_in.flap.PVS.servo_motor.servo_position_cmd_UNIT_deg",
    "EAS__m_s":             "flap_aero_values_in.aero.equivalent_airspeed_UNIT_m_d_s",
    "Pressure_Altitude__m": "flap_aero_values_in.aero.pressure_altitude_UNIT_m",
    "ISA_Delta__K":         "flap_aero_values_in.aero.delta_T_ISA_UNIT_K",
    "HV_level":             "flap_aero_values_in.flap.flap_structure.v_dc_wing_flap_interface_UNIT_V"
}
outputs = {
    "T_winding":            "flap_aero_values_out.flap.engine.engine_thermal.T_winding_UNIT_degC",
    "T_magnet":             "flap_aero_values_out.flap.engine.engine_thermal.T_magnet_UNIT_degC",
    "T_stator_core":        "flap_aero_log.flap.engine.engine_thermal.T_stator_core_UNIT_degC",
    "T_junction":           "flap_aero_values_out.flap.engine.engine_thermal.T_junction_UNIT_degC",
    "T_front_bearing":      "flap_aero_values_out.flap.engine.engine_thermal.T_front_bearing_UNIT_degC",
    "T_rear_bearing":       "flap_aero_values_out.flap.engine.engine_thermal.T_rear_bearing_UNIT_degC"
}
# fmt: on
sim.set_mission_variables(input_vars=inputs, output_vars=outputs)

# Run the simulation
sim.run()

# Plot simulation results
figures = sim.plot_results()

for name, figure in zip(outputs, figures):
    figure.write_image(f"{name}.png")
