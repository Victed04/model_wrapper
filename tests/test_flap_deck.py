import numpy as np
import pandas.testing as pdt
import pandas as pd
import pytest
import logging
import ast
from model_wrapper.Sweep import Sweep
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))


logging.basicConfig(level=logging.INFO)


@pytest.fixture(scope="class", params=[{"version": "Mk12_Clean_CPC_Flap_Deck_2024-03-18_00-21_T_00_Filled"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="flap_deck")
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


class TestFlapDeck():
    tolerance = 1e-5

    @pytest.mark.parametrize("reference", ["sweep.csv"], indirect=True)
    def test_run_sweep(self, model, reference):
        """ Test for running a sweep and comparing against reference data. """
        # Variable to be tested
        var_to_test = "massflow"

        # Set initial model settings and update matlab model
        filter = {
            "pressure_altitude": {"value": 0.0, "absolute": 0.0},
            "Delta_T_ISA": {"value": 0.0, "absolute": 0.0},
            "airspeed": {"value": 50.0, "relative": 0.05},
            "flap_angle": {"value": 0.0, "absolute": 0.0},
            "rpm": {"value": 12000.0, "absolute": 50},
            "BDC_flag": {"value": "true"}
        }
        model.set_settings(json_input=filter)

        # Run multi-sweep
        sweep = {
            "rpm": {"min": 0, "max": 12000, "step": 100}
        }
        results = Sweep.run_sweeps(model=model, sweep_settings=sweep,
                                   output_vars=[var_to_test])

        # Convert lists to numpy arrays
        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(
            np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestFlapDeck.tolerance)
