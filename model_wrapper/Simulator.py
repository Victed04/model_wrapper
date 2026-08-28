from .models.flap_aero.FLAP_AERO import FLAP_AERO
from .models.flap_internal_aero.FLAP_INTERNAL_AERO import FLAP_INTERNAL_AERO
from .models.flap_internal_aero_lilipace.FLAP_INTERNAL_AERO_LILIPACE import FLAP_INTERNAL_AERO_LILIPACE
from .models.engine_deck.ENGINE_DECK import ENGINE_DECK
from .models.vam.VAM import VAM
from .models.lilipace_eps.LILIPACE_EPS import LILIPACE_EPS
from .models.soc.SOC import SOC
from .helpers.excel_parser import *

from typing import Union, List, Dict
import pandas as pd
import plotly.graph_objects as go
import plotly
import numpy as np
from scipy import interpolate
from tqdm import tqdm


class Simulator():
    """
    Helper class for running a transient simulation. Mission input data can be provided through an Excel file or directly
    via a pandas dataframe.

    Simulation results can be returned as dataframe, csv file, figures.
    """

    # List of allowed models
    allowed_models = [FLAP_AERO, FLAP_INTERNAL_AERO, FLAP_INTERNAL_AERO_LILIPACE,
                      ENGINE_DECK, VAM, LILIPACE_EPS, SOC]

    def __init__(self, model: any):
        assert any(isinstance(model, allowed_model)
                   for allowed_model in Simulator.allowed_models), f"Unsupported model '{type(model).__name__}' given to Simulator. Supported models are {[allowed_model.__name__ for allowed_model in Simulator.allowed_models]}."
        assert hasattr(
            model, 'solver_step_size'), "solver_step_size not defined for provided model."

        # Reference to Matlab model object
        self.model = model

        # Simulation input and output dataframes
        self.input = None
        self.output = None

        # Simulation meta data
        self.t0 = None
        self.t1 = None
        self.mission_vars = {}
        self.time_var = ''

    def load_mission(self, source: Union[pd.DataFrame, str], time_column: str, t0: float = None, t1: float = None, sheet_name: str = None, unsteady: bool = True):
        """
        Function for loading time-dependent data from a given pandas dataframe or 
        Excel, or CSV file. For a given Excel sheet the sheet_name has to be specified.

        The input data is resampled according to the solver_step_size defined
        by the model, and eventually saved as a pandas Dataframe in self.input.
        """
        # Load data from Excel file or DataFrame
        if isinstance(source, str) and source.endswith('xlsx'):
            assert sheet_name, "No sheet name provided."
            print("Loading mission data from provided Excel file.")

            # Load data
            df = load_excel_sheet(excel_file=source, sheet_name=sheet_name)
        elif isinstance(source, str) and source.endswith('csv'):
            print("Loading mission data from provided CSV file.")

            # Load data
            if os.path.exists(source):
                df = pd.read_csv(source)
            else:
                raise FileNotFoundError(f'Could not find CSV file {source}.')
        elif isinstance(source, pd.DataFrame):
            print("Loading mission data from provided dataframe.")

            # Load data
            df = source
        else:
            raise ValueError(
                f"Provided data source for Simulator().load_mission() is not valid.")

        # Validate simulation time inputs
        assert hasattr(
            df, time_column), f"Input data has no time colum '{time_column}'"
        self.time_var = time_column

        if t0:
            assert t0 >= 0.0, f"Mission start time t0 = {t0} must be greater equal 0.0"
            self.t0 = t0
        else:
            self.t0 = df[self.time_var].min()
        if t1:
            assert t1 > 0.0, f"Mission end time t1 = {t1} must be greater 0.0"
            self.t1 = t1
        else:
            self.t1 = df[self.time_var].max()

        assert self.t1 > self.t0, f"Mission end time t1 = {self.t1} must be greater than mission start time t0 = {self.t0}"
        assert self.t0 >= df[self.time_var].min(
        ), f"Mission start time t0 = {self.t0} outside input time range."
        assert self.t1 <= df[self.time_var].max(
        ), f"Mission start time t1 = {self.t1} outside input time range."

        def resample_mission(source_df: pd.DataFrame, time_column: str, sampling_time: float) -> pd.DataFrame:
            # Initialize output dataframe
            out_df = pd.DataFrame({time_column: np.arange(
                self.t0, self.t1 + 1.0e-6, sampling_time)})

            # Set time column as index
            source_df.set_index(time_column)
            out_df.set_index(time_column, drop=False, inplace=True)

            # Define input and output time values
            x_in = source_df[time_column].values
            x_out = out_df[time_column].values

            # Resample all columns in dataframe
            for col in source_df.columns:
                if col == time_column:
                    continue

                # Differentiate numeric and non-numeric columns
                if pd.api.types.is_numeric_dtype(source_df[col]):
                    # Create interpolant
                    y_in = source_df[col].values
                    interpolant = interpolate.interp1d(
                        x_in, y_in, kind='linear', fill_value='extrapolate')

                    # Evaluate interpolant
                    out_df[col] = interpolant(x_out)
                else:
                    # Fill non-numeric column using forward fill
                    out_df[col] = source_df[col].reindex(
                        out_df.index, method='ffill')

            return out_df

        if unsteady:
            # Resample input
            print(f"Resampling mission data to {self.model.solver_step_size}")
            df = resample_mission(source_df=df, time_column=self.time_var,
                                  sampling_time=self.model.solver_step_size)

        self.input = df

    def set_mission_variables(self, input_vars: Dict, output_vars: Dict, input_as_settings: bool = False) -> None:
        """
        Function for setting the mission variables:
            input_vars:     Variables which change during the simulation.
            output_vars:    Result variables retrieved from the model.
        """
        assert hasattr(
            self, 'model') and self.model is not None, "Model not properly initialized."
        assert self.input is not None, "Simulator input data is empty. Please load a mission first."
        if not input_as_settings:
            # Validate input variables
            for var_input, var_library in input_vars.items():
                # Check whether var_input is part of the input dataframe
                assert hasattr(
                    self.input, var_input), f"Input mission data does not contain column '{var_input}'."

                # Check whether var_library is a model input
                assert self.model.get_input_key(
                    variable=var_library) is not None, f"Could not find input library variable {var_library}."
        else:
            # Validate input variables
            for var_library, var_input in input_vars.items():
                # Check whether var_input is part of the input dataframe
                if isinstance(var_input, list):
                    for _inputs in var_input:
                        assert hasattr(
                            self.input, _inputs), f"Input mission data does not contain column '{_inputs}'."
                else:
                    assert hasattr(
                        self.input, var_input), f"Input mission data does not contain column '{var_input}'."

                # Check whether var_library is a model input
                assert self.model.get_input_key(
                    variable=var_library) is not None, f"Could not find input library variable {var_library}."

        # Validate output variables
        for var_output, var_library in output_vars.items():
            # Check whether var_library is a model output
            assert self.model.get_output_key(
                variable=var_library) is not None, f"Could not find output library variable {var_library}."

        # Set member
        self.mission_vars["inputs"] = input_vars
        self.mission_vars["outputs"] = output_vars

    def run(self, input_as_settings: bool = False) -> None:
        """
        Function for running the time-dependent simulation.
        """
        assert hasattr(
            self, 'model') and self.model is not None, "Model not properly initialized."
        assert self.input is not None, "Simulator input data is empty. Please load a mission first."
        assert self.mission_vars, "Mission variables are empty. Please set mission variables first."

        input_vars = self.mission_vars["inputs"]
        output_vars = self.mission_vars["outputs"]
        nsteps = len(self.input[self.time_var])

        print(
            f"Running mission: t0 = {self.t0}, t1 = {self.t1}, nsteps = {nsteps}")

        results = {}
        results["time"] = self.input[self.time_var].tolist()
        for col in output_vars:
            results[col] = []

        for index, row in tqdm(self.input.iterrows(), total=nsteps, desc="Progress: ", ncols=100):
            # Get and set new settings
            if not input_as_settings:
                settings = {input_vars[key]: value for key,
                            value in row[input_vars.keys()].to_dict().items()}
            else:
                settings = {}
                for key, value in input_vars.items():
                    if isinstance(value, list):
                        settings[key] = [row[v] for v in value]
                    else:
                        settings[key] = row[value]
            self.model.set_settings(json_input=settings)

            # Update model
            self.model.update_library(only=set(settings.keys()))

            try:
                # Step model
                self.model.step()

                # Get results
                _, model_results = self.model.get_results(
                    subset=set(output_vars.values()))
                for col, col_library in output_vars.items():
                    results[col].append(model_results[col_library])
            except Exception as e:
                print(
                    f'Model execution for {self.model.MODEL_NAME_PREFIX} has failed. Return result up to this point.')
                break

        self.output = pd.DataFrame(results)
        self.output.set_index("time", inplace=True)

    def get_results(self, csv_file: str = "") -> pd.DataFrame:
        """
        Function for retrieving the output dataframe and optionally saving the results
        as a CSV file.
        """
        assert self.output is not None, "Simulator output data is empty. Run a simulation first."

        if csv_file:
            self.output.to_csv(csv_file)

        return self.output

    def plot_results(self, title: str = "") -> List[go.Figure]:
        """
        Function for plotting simulation results.
        """
        assert self.output is not None, "Simulator output data is empty. Run a simulation first."

        print("Plotting results.")

        def get_linestyle(index: int) -> str:
            """Function for returning a linestyle based on index."""
            linestyles = ['solid', 'dot', 'dash', 'longdash',
                          'dashdot', 'longdashdot', '5px 2px', '2px 1px 2px 2px']
            nstyles = len(linestyles)
            return linestyles[index % nstyles]

        def get_linecolor(index: int) -> str:
            """Function for returning a linecolor based on index."""
            color_scheme = plotly.colors.DEFAULT_PLOTLY_COLORS
            ncolors = len(color_scheme)
            return color_scheme[index % ncolors]

        # Figure Meta
        output_vars = self.mission_vars["outputs"]
        nfigures = len(output_vars)
        margins = dict(l=0, r=0, t=30, b=40)

        figures = [go.Figure() for i in range(nfigures)]

        for ((yvar, yvar_lib), figure) in zip(output_vars.items(), figures):

            nentries = len(self.output[yvar].iloc[0])
            for line_idx in range(nentries):
                figure.add_trace(go.Scatter(x=self.output.index.values, y=self.output[yvar].apply(lambda x: x[line_idx]),
                                            name="", mode="lines",
                                            legendgroup="",
                                            legendgrouptitle_text="",
                                            showlegend=False,
                                            line=dict(dash=get_linestyle(0),
                                                      color=get_linecolor(
                                                          line_idx),
                                                      width=2
                                                      )
                                            )
                                 )

            figure.update_layout(title=dict(text=title, font=dict(size=14), xref="paper", yref="container", x=0.0, y=0.97),
                                 margin=margins,
                                 xaxis_title="time [s]",
                                 yaxis_title=yvar)

        return figures
