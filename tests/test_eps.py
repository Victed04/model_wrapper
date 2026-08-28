import sys
import numpy as np
import pandas.testing as pdt
import pandas as pd
import pytest
import logging
import ast

import os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.Sweep import Sweep
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Simulator import Simulator


logging.basicConfig(level=logging.INFO)


@pytest.fixture(scope="class", params=[{"version": "1_2_0"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="lilipace_eps")
    model.load(version=request.param["version"])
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
    df = pd.read_csv(reference_file,index_col=0 )

    return df


class TestEPS():
    #tolerance = 1e-5
    tolerances = {
        "Voltage_in_V"      : 1e-5, 
        "state_of_charge"   : 1e-6, 
        "Pack_Voltage_in_V" : 1e-4
    }

    @pytest.mark.parametrize("reference", ["simulation.csv"], indirect=True)
    def test_run_mission(self, model, reference):
        """ Test for running example8.py simulation from tests/flightpath_lilipace.csv
          and comparing against reference data. """
        # Variable to be tested
        #var_to_test = "massflow"
        vars_to_test = ["Voltage_in_V", 
                        "state_of_charge", 
                        "Pack_Voltage_in_V"
                        ]
        reference = reference[vars_to_test]
        # -- insert exampl8.py stuff --
        model.solver_step_size = 0.1

        # Create simulator object and load mission from CSV file
        sim = Simulator(model=model)
        sim.load_mission(source=os.path.join(os.path.dirname(__file__), "flightpath_lilipace.csv"),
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
        sim.input["delta_t_in_s"] =                         model.solver_step_size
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
        model.set_settings(json_input=initial_settings)
        model.update_library()
        model.init()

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

        # Run the simulation
        sim.run()

        results = sim.output

        # Compare results
        for var_to_test in vars_to_test:
            # Convert lists to numpy arrays
            reference[var_to_test] = reference[var_to_test].apply(
                lambda x: ast.literal_eval(str(x))).apply(np.array)
            # not the same as
            #reference[var_to_test]  = reference[var_to_test].to_numpy()
            results[var_to_test] = results[var_to_test].apply(np.array)
            # this is the same as 
            #results[var_to_test]    = results[var_to_test].to_numpy()
                        
            pdt.assert_series_equal(
                reference[var_to_test], results[var_to_test], atol=TestEPS.tolerances[var_to_test])