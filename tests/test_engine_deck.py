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


@pytest.fixture(scope="class", params=[{"version": "release_1_1"}])
def model(request):
    # Setup
    model = MODEL_FACTORY.create(type="engine_deck")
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


class TestEngineDeck():
    tolerance = 1e-5

    def test_run_step(self, model):
        """ Test for whether any correct data gets returned. """
        # Variable to be tested
        var_to_test = "massflow"

        # Set initial model settings and update matlab model
        settings = {
            "airspeed": 63.3,
            "Delta_T_ISA": 0.0,
            "pressure_altitude": 3048,
            "rpm": 10000,
            "van_angle": 0
        }
        reference = {"massflow": [7.361360605359419]}
        
        model.set_settings(json_input=settings)
        model.update_library()

        # Run single step
        model.step()
        _, results = model.get_results(subset=["massflow"])

        # Compare results
        assert results[var_to_test] == pytest.approx(reference[var_to_test], abs=TestEngineDeck.tolerance)

    @pytest.mark.parametrize("reference", ["sweep.csv"], indirect=True)
    def test_run_sweep(self, model, reference):
        """ Test for running a sweep and comparing against reference data. """
        # Variable to be tested
        var_to_test = "massflow"

        # Set initial model settings and update matlab model
        settings = {
            "airspeed": 63.3,
            "Delta_T_ISA": 0.0,
            "pressure_altitude": 3048,
            "rpm": 10000,
            "van_angle": 0
        }
        model.set_settings(json_input=settings)
        model.update_library()

        # Run single sweep
        sweep = {
            "rpm": {"min": 0, "max": 12000, "step": 1000}
        }
        results = Sweep.run_sweeps(model=model, sweep_settings=sweep,
                                   output_vars=[var_to_test])
        # Convert lists to numpy arrays
        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestEngineDeck.tolerance)

    @pytest.mark.parametrize("reference", ["multi_sweep.csv"], indirect=True)
    def test_run_multi_sweep(self, model, reference):
        """ Test for running a multi sweep and comparing against reference data. """
        # Variable to be tested
        var_to_test = "massflow"

        # Set initial model settings and update matlab model
        settings = {
            "airspeed": 63.3,
            "Delta_T_ISA": 0.0,
            "pressure_altitude": 3048,
            "rpm": 10000,
            "van_angle": 0
        }
        model.set_settings(json_input=settings)
        model.update_library()

        # Run multi sweep
        sweep = {
            "rpm": {"min": 0, "max": 12000, "step": 1000},
            "van_angle": {"min": 0, "max": 5, "step": 1}
        }
        results = Sweep.run_sweeps(model=model, sweep_settings=sweep,
                                   output_vars=[var_to_test])

        # Convert lists to numpy arrays
        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestEngineDeck.tolerance)

    @pytest.mark.parametrize("reference", ["simulation.csv"], indirect=True)
    def test_run_simulator(self, model, reference):
        """ Test for running a simulation and comparing against reference data. """
        # Variable to be tested
        var_to_test = "massflow"

        # Create simulator object and load mission from Excel file
        sim = Simulator(model=model)
        sim.load_mission(source=os.path.join(os.path.dirname(__file__), "bdd_mission.xlsx"),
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

        # Run the simulation and get results
        sim.run()
        results = sim.get_results()

        # Convert lists to numpy arrays
        reference.set_index("time", inplace=True)

        reference[var_to_test] = reference[var_to_test].apply(
            lambda x: ast.literal_eval(str(x))).apply(np.array)
        results[var_to_test] = results[var_to_test].apply(np.array)

        # Compare results
        pdt.assert_series_equal(
            reference[var_to_test], results[var_to_test], atol=TestEngineDeck.tolerance)
