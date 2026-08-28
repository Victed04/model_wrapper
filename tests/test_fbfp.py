import numpy as np
import pandas.testing as pdt
import pandas as pd
import pytest
import logging
import ast
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.Sweep import Sweep
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY


logging.basicConfig(level=logging.INFO)


@pytest.fixture(scope="class", params=[{"version": "18"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="fbfp")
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
    df = pd.read_csv(reference_file)

    return df


class TestFBFP():
    tolerance = 1e-5

    @pytest.mark.parametrize("reference", ["multi_sweep.csv"], indirect=True)
    def test_run_sweep(self, model, reference):
        """ Test for running a sweep and comparing against reference data. """
        # Variable to be tested
        vars_to_test_num = [
            "Torque_Total","Mass_Flow","Tstd_x","Tstd_z","Tstd_y","Shaft_Power"
        ]
        vars_to_test_str = ["RunID", "EngineID"]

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
        # Set initial model settings and update matlab model
        filter = {
            "pressure_altitude": {"value": pressure_altitude, "absolute": 200.0},
            "Delta_T_ISA": {"value": Delta_T_ISA, "absolute": 20.0},
            "airspeed": {"value": airspeed, "relative": 0.05},
            "flap_angle": {"value": flap_angle, "absolute": 10.0},
            "rpm": {"value": rpm, "absolute": 50},
            "aoa": {"value": 1.5, "absolute": 5},
            "aos": {"value": 1.5, "absolute": 5},
        }
        model.set_settings(json_input=filter)

        # Run multi-sweep
        sweep = {
            "rpm": {"min": 0, "max": 12000, "step": 100},
            "airspeed": [0, 25, 45.0, 67.5]
        }
        results = Sweep.run_sweeps( model=model, sweep_settings=sweep, 
                 output_vars=vars_to_test_num)

        # Compare results
        for var_to_test in vars_to_test_num+vars_to_test_str:
            # Convert lists to numpy arrays
            reference[var_to_test] = reference[var_to_test].apply(
                lambda x: ast.literal_eval(str(x))).apply(np.array)
            results[var_to_test] = results[var_to_test].apply(np.array)
            # atol irrelevant for string comparisons
            pdt.assert_series_equal(
                reference[var_to_test], results[var_to_test], atol=TestFBFP.tolerance) 
        
