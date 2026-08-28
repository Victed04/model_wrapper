import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Sweep import Sweep
from model_wrapper.Simulator import Simulator

import ast
import logging
import pytest
import pandas as pd
import pandas.testing as pdt
import numpy as np

logging.basicConfig(level=logging.INFO)


@pytest.fixture(scope="class", params=[{"version": "7_1_0_S"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="flap_aero")
    model.load_library(version=request.param["version"])
    yield model

    # Teardown
    del model


@pytest.fixture(scope="function")
def reference(request, model):
    # Get version specicif model name from model fixture
    model_name = model.MODEL_NAME

    # Load reference data
    suffix = request.param
    reference_file = os.path.join(os.path.dirname(
        __file__), "reference", f"{model_name}_{suffix}")
    df = pd.read_csv(reference_file)

    return df


class TestFlapAero():
    tolerance = 1e-5

    @pytest.mark.parametrize("reference", ["simulation.csv"], indirect=True)
    def test_run_simulator(self, model, reference):
        """ Test for running a simulation and comparing against reference data. """
        # Variable to be tested
        var_to_test = "T_junction"

        # Create simulator object and load mission from Excel file
        sim = Simulator(model=model)
        sim.load_mission(source=os.path.join(os.path.dirname(__file__), "bdd_mission.xlsx"),
                         time_column="time", t1=50.0, sheet_name="03a_Cycle_short_range")

        # Overwrite some model defaults
        # fmt: off
        default_settings = {
            "flap_aero_ic.flap.flap_structure.v_dc_wing_flap_interface_UNIT_V":     sim.input.iloc[0]["HV_level"],
            "flap_aero_ic.flap.flap_structure.servo_position_UNIT_deg":             sim.input.iloc[0]["flap"],
            "flap_aero_ic.flap.engine.engine_thermal.T_engine_UNIT_degC":           [-40+(i)*5 for i in range(model.ncomponents)],
            "flap_aero_ic.flap.engine.engine_thermal.T_front_bearing_UNIT_degC":    [-40+(i)*5 for i in range(model.ncomponents)],
            "flap_aero_ic.flap.engine.engine_thermal.T_rear_bearing_UNIT_degC":     [-40+(i)*5 for i in range(model.ncomponents)],
            "flap_aero_ic.flap.engine.engine_thermal.T_ecu_UNIT_degC":              [-40+(i)*5 for i in range(model.ncomponents)],
            "flap_aero_events_in.aero.enable_installation_effects":                 True
        }
        # fmt: on
        model.set_settings(json_input=default_settings)
        model.update_library()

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
        results = sim.get_results()

        # Convert lists to numpy arrays
        reference.set_index("time", inplace=True)

        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestFlapAero.tolerance)
