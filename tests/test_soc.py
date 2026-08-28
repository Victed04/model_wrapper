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


@pytest.fixture(scope="class", params=[{"version": "1.3"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="soc")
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


class TestSOC():
    tolerance = 1e-5

    @pytest.mark.parametrize("reference", ["sweep.csv"], indirect=True)
    def test_run_sweep(self, model, reference):
        """ Test for running a sweep and comparing against reference data. """
        # Variable to be tested
        #var_to_test = "massflow"
        vars_to_test = ["SoC"]
        reference = reference[vars_to_test]
        
        sweep = {
            "U": {"min": 2.5, "max": 4.2, "step": 0.01}
        }

        output_vars = ['SoC']

        results = Sweep.run_sweeps(model=model, sweep_settings=sweep, output_vars=output_vars)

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
                reference[var_to_test], results[var_to_test], atol=TestSOC.tolerance)