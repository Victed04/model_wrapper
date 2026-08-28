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


@pytest.fixture(scope="class", params=[{"version": "tag_3_3_2"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="vam")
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


class TestVAM():
    tolerance = 1e-5

    @pytest.mark.parametrize("reference", ["sweep.csv"], indirect=True)
    def test_run_sweep(self, model, reference):
        """ Test for running a sweep and comparing against reference data. """
        # Variable to be tested
        var_to_test = "VAM_log.C_aero_log.C_ac_UNIT_none.C_L_surface_UNIT_none"
        
        # Set initial model settings and update matlab model
        settings = {
            "airspeed": 5.0,
            "cmu": 10.71,
            "VAM_values_in.rho_UNIT_kg_d_m3": 1.225,
            #"VAM_values_in.alpha_UNIT_deg": 0.0,
            #"VAM_values_in.beta_UNIT_deg": -10.0,
            "useInput_euler_angles" : True, 
            "pitch_UNIT_deg" : 0.,
            "yaw_UNIT_deg": 10.0,
            "VAM_values_in.servo_position_UNIT_deg": 70.0
        }
        model.set_settings(json_input=settings)
        model.update_library()

        # Run single sweep
        sweep = {
            #"VAM_values_in.alpha_UNIT_deg": {"min": -170.0, "max": 170.0, "step": 1.0}
            'pitch_UNIT_deg' : {"min": -170.0, "max": 170.0, "step": 1.0},
        }
        results = Sweep.run_sweeps(model=model, sweep_settings=sweep,
                                   output_vars=[var_to_test])

        # Convert lists to numpy arrays
        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestVAM.tolerance)

    @pytest.mark.parametrize("reference", ["multi_sweep.csv"], indirect=True)
    def test_run_multi_sweep(self, model, reference):
        """ Test for running a multi sweep and comparing against reference data. """
        # Variable to be tested
        var_to_test = "VAM_log.C_aero_log.C_ac_UNIT_none.C_L_surface_UNIT_none"

        # Set initial model settings and update matlab model
        settings = {
            "airspeed": 5.0,
            "cmu": 10.71,
            "VAM_values_in.rho_UNIT_kg_d_m3": 1.225,
            #"VAM_values_in.alpha_UNIT_deg": 0.0,
            #"VAM_values_in.beta_UNIT_deg": -10.0,
            "useInput_euler_angles" : True, 
            "pitch_UNIT_deg" : 0.,
            "yaw_UNIT_deg": 10.0,            
            "yaw_UNIT_deg" : 10., 
            "VAM_values_in.servo_position_UNIT_deg": 70.0
        }
        model.set_settings(json_input=settings)
        model.update_library()

        # Run multi sweep
        sweep = {
            'pitch_UNIT_deg' : {"min": -170.0, "max": 170.0, "step": 1.0},
            "VAM_values_in.servo_position_UNIT_deg": {"min": 50.0, "max": 110.0, "step": 20.0}
        }
        results = Sweep.run_sweeps(model=model, sweep_settings=sweep,
                                   output_vars=[var_to_test])

        # Convert lists to numpy arrays
        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestVAM.tolerance)