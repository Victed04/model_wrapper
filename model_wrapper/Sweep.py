from .MODEL_BASE import MODEL_BASE
from .models.flap_internal_aero.FLAP_INTERNAL_AERO import FLAP_INTERNAL_AERO
from .models.flap_internal_aero_lilipace.FLAP_INTERNAL_AERO_LILIPACE import FLAP_INTERNAL_AERO_LILIPACE
from .models.flap_aero.FLAP_AERO import FLAP_AERO
from .models.engine_deck.ENGINE_DECK import ENGINE_DECK
from .models.vam.VAM import VAM
from .models.lilipace_eps.LILIPACE_EPS import LILIPACE_EPS
from .models.soc.SOC import SOC

from .DISCRETE_DATA_BASE import DISCRETE_DATA_BASE
from .data.wffp.WFFP import WFFP
from .data.flap_deck.FLAP_DECK import FLAP_DECK
from .data.fbfp.FBFP import FBFP

import pandas as pd
from typing import Dict, List, Union
import plotly.graph_objects as go
import plotly
import numpy as np


class Sweep():
    """
    Class for sweeping objects of type MODEL_BASE and DISCRETE_DATA_BASE.
    """
    # List of allowed models that this class supports
    model_base_types = [FLAP_INTERNAL_AERO, FLAP_INTERNAL_AERO_LILIPACE,
                        FLAP_AERO, ENGINE_DECK, VAM, LILIPACE_EPS, SOC]
    data_base_types = [WFFP, FLAP_DECK, FBFP]

    allowed_models = model_base_types + data_base_types

    @staticmethod
    def check_sweep_settings(model: any = None, sweep_results: pd.DataFrame = None, sweep_settings: Dict = None) -> None:
        if sweep_settings is None:
            raise ValueError("Sweep settings not defined!")
        if model == None and sweep_results is None:
            raise ValueError(
                "Either model or sweep results has to be defined!")

        # Check sweep definitions for correctness
        errors = []
        for key, value in sweep_settings.items():
            if isinstance(value, dict):
                if not all(k in value for k in ["min", "max", "step"]):
                    errors.append(
                        key + ": 'min', 'max', 'step' not defined")
                else:
                    if value["step"] <= 0:
                        errors.append(
                            key + ": Step size cannot be 0 or negative")
                    if value["min"] >= value["max"]:
                        errors.append(
                            key + ": Min value cannot be larger than or equal to max value")
            elif isinstance(value, list):
                if not value:
                    errors.append(key + ": List of values is empty.")
                if len(value) != len(set(value)):
                    errors.append(key + ": Duplicate values specified")
                if not all(isinstance(item, (int, float)) for item in value):
                    errors.append(key + ": Values must be int or float")
                if not all(value[i] <= value[i+1] for i in range(len(value)-1)):
                    errors.append(
                        key + ": List of values not monotonically increasing")

        if errors:
            str = f"Sweep definition error(s): {', '.join(errors)}."
            raise ValueError(str)

        if model is not None:
            sweep_opt = model.get_sweep_options()

            # Check if sweeps allowed in model
            if any(key not in sweep_opt and key not in sweep_opt.values() for key in sweep_settings.keys()):
                result = [key for key in sweep_settings.keys(
                ) if key not in sweep_opt and key not in sweep_opt.values()]
                result_str = ', '.join(result)
                raise ValueError(
                    f"Unknown sweep settings specified for model '{type(model).__name__}': {result_str}.")

        if sweep_results is not None:
            for key in sweep_settings.keys():
                if key not in sweep_results["settings"].iloc[0]:
                    raise ValueError(f"{key} is not part of the sweep results")

    @staticmethod
    def _run_model_sweeps(model: any = None, sweeps: List = None, output_vars: list = []) -> pd.DataFrame:
        """Function for running sweeps on objects of type MODE_BASE."""

        # Initialize the model
        model.init()

        # Run sweeps and save results
        all_data = []
        for sweep in sweeps:
            model.set_settings(json_input=sweep, update=True)
            model.update_library(only=list(sweep.keys()))

            try:
                model.step()

                if output_vars:
                    settings, results = model.get_results(subset=output_vars)
                else:
                    settings, results = model.get_results()

                combined = {"settings": settings, **results}

                all_data.append(combined)
            except Exception as e:
                pass
                # raise RuntimeError(
                #     f"Error occured in Sweep: run_single_sweep(): {e}")

        results = pd.DataFrame(all_data)

        # Return pandas DataFrame
        return results

    @staticmethod
    def _run_data_sweeps(model: any = None, sweeps: List = None, output_vars: list = []) -> pd.DataFrame:
        """Function for running sweeps on objects of type DISCRETE_DATA_BASE."""

        # Run sweeps and save results
        all_data = []
        for sweep in sweeps:

            # Create filter by gathering all sweep settings
            sweep_filter = {}
            for key, value in sweep.items():
                sweep_filter[key] = {}

                # Get default / set filter
                default_filter = model.get_filter(subset=key, default=True)
                set_filter = model.get_filter(subset=key)

                sweep_filter[key] = set_filter[key] if set_filter else default_filter[key]

                # Overwrite "value" by current sweep value
                sweep_filter[key]["value"] = value

            # Set filter
            model.set_settings(json_input=sweep_filter, update=True)

            # Query data and add filter settings to dataframe
            filter_settings, filtered_df = model.query_data(
                subset=output_vars, add_source_values=True)

            if not filtered_df.empty:
                settings = {}
                for key, value in filter_settings.items():
                    settings[key] = value["value"]

                filtered_df["settings"] = [settings] * len(filtered_df)

                all_data.append(filtered_df)

        # Stack results
        if all_data:
            results = pd.concat(
                all_data, ignore_index=True) if all_data else pd.DataFrame
        else:
            results = pd.DataFrame()

        return results

    @staticmethod
    def run_sweeps(model: any = None, sweep_settings: Dict = None, output_vars: list = []) -> pd.DataFrame:
        """Interface function for running sweeps on different objects."""

        if model == None:
            raise ValueError(
                "Cannot run model sweep without model reference.")
        elif all(not isinstance(model, allowed_model) for allowed_model in Sweep.allowed_models):
            raise ValueError(f"Unsupported model type {type(model)}")

        # Check sweep settings
        Sweep.check_sweep_settings(model=model, sweep_settings=sweep_settings)

        # Get sweep parameters
        sweeps = list(sweep_settings.keys())

        # Get sweep ranges
        sweeps_ranges = []
        for _, value in sweep_settings.items():
            if isinstance(value, dict):
                sweeps_ranges.append(
                    np.arange(value["min"], value["max"] + 1.0e-6, value["step"]))
            elif isinstance(value, list):
                sweeps_ranges.append(np.array(value))

        # Get all the combination of different ranges and export to list of dict
        idx_combinations = list(np.ndindex(
            *[r.shape[0] for r in sweeps_ranges]))
        combinations = [{sweeps[i]: sweeps_ranges[i][j]
                         for i, j in enumerate(c)} for c in idx_combinations]

        assert combinations, f"Sweep settings resulted in zero sweep runs."

        # Distinguish MODEL_BASE and DISCRETE_DATA_BASE types
        if isinstance(model, MODEL_BASE):
            return Sweep._run_model_sweeps(
                model=model, sweeps=combinations, output_vars=output_vars)
        elif isinstance(model, DISCRETE_DATA_BASE):
            return Sweep._run_data_sweeps(
                model=model, sweeps=combinations, output_vars=output_vars)

    @staticmethod
    def plot_sweeps(model: any = None, figures: List[go.Figure] = [], sweep_results: pd.DataFrame = None, xvar: str = "", x2var: str = "", yvars: list = [], title: str = "", legend_prefix: str = "", legend_group: str = "", component: Union[int, str, list] = "", ncomponents: int = None, config_idx: int = 0, sweep_settings: dict = None) -> List[go.Figure]:
        if model == None:
            raise ValueError(
                "Cannot plot sweep without model reference.")
        elif all(not isinstance(model, allowed_model) for allowed_model in Sweep.allowed_models):
            raise ValueError(f"Unsupported model type {type(model)}")
        if isinstance(sweep_results, pd.DataFrame):
            if sweep_results.empty:
                print(
                    f"Sweep results for model '{type(model).__name__}' are empty!")
                return figures if figures else [go.Figure() for i in range(len(yvars))]
        elif sweep_results is None:
            raise ValueError("Sweep results are empty!")
        if xvar == "":
            raise ValueError("Undefined x axis for plotting!")
        elif xvar not in sweep_results["settings"].iloc[0]:
            raise ValueError(f"{xvar} is not part of the sweep results.")
        if x2var != "":
            if x2var not in sweep_results["settings"].iloc[0]:
                raise ValueError(f"{x2var} is not part of the sweep results.")
            else:
                plot_3d = True
        else:
            plot_3d = False
        if not yvars:
            raise ValueError("Undefined list of variables to be plotted!")
        else:
            for yvar in yvars:
                if not hasattr(sweep_results, yvar):
                    raise ValueError(
                        f"{yvar} is not part of the sweep results.")
        if sweep_settings is not None:
            if xvar not in sweep_settings:
                raise ValueError(f"{xvar} is not part of the sweep variables.")
            Sweep.check_sweep_settings(
                sweep_results=sweep_results, sweep_settings=sweep_settings)

        if ncomponents is None:
            raise ValueError("Undefined max number of components!")

        # Check plot mode
        components = []
        if isinstance(component, int):
            if component < 0:
                raise ValueError(
                    f"Component index {component} for plotting out of range!")
            elif component >= ncomponents:
                components = [0]
            else:
                components = [component]
        elif isinstance(component, str):
            if component == "all":
                components = [i for i in range(ncomponents)]
            else:
                raise ValueError(
                    f"Unknown component plotting mode {component} specified!")
        elif isinstance(component, list):
            unique_components = set()
            for i in component:
                if not isinstance(i, int):
                    raise ValueError(
                        f"Specified component {i} is not of type int!")
                if i < 0:
                    raise ValueError(
                        f"Component index {i} for plotting out of range!")
                elif i >= ncomponents:
                    unique_components.add(0)
                else:
                    unique_components.add(i)

            components = list(unique_components)
        else:
            raise ValueError(
                f"Unknown component configuration {component} specified!")

        def get_linestyle(index: int) -> str:
            """Function for returning a linestyle based on index."""
            linestyles = ['solid', 'dot', 'dash', 'longdash',
                          'dashdot', 'longdashdot', '5px 2px', '2px 1px 2px 2px']
            nstyles = len(linestyles)
            return linestyles[index % nstyles]

        def get_markerstyle(index: int) -> str:
            """Function for returning a linestyle based on index."""
            symbolstyles = ['star-open', 'diamond-open', 'circle-open', 'square-open',
                            'cross-open', 'diamond-tall-open', 'hexagon-open', 'star-diamond-open']
            nstyles = len(symbolstyles)

            return symbolstyles[index % nstyles]

        def get_markerstyle_3d(index: int) -> str:
            """Function for returning a linestyle based on index."""
            symbolstyles = ['circle', 'circle-open', 'cross', 'diamond',
                            'diamond-open', 'square', 'square-open', 'x']
            nstyles = len(symbolstyles)

            return symbolstyles[index % nstyles]

        def get_color(index: int) -> str:
            """Function for returning a color based on index."""
            color_scheme = plotly.colors.DEFAULT_PLOTLY_COLORS
            ncolors = len(color_scheme)
            return color_scheme[index % ncolors]

        def get_color_3d(index: int) -> str:
            """Function for returning a colorscale based on index."""
            color_scheme = ["Viridis", "Electric", "Cividis", "Jet", "Earth", "Rainbow", "Plasma", "Inferno",
                            "Magma", "Hot"]
            ncolors = len(color_scheme)
            return color_scheme[index % ncolors]

        def get_opacity(index: int) -> float:
            """Function for returning the opacity factor base on index."""
            return 1.0 / (index + 1.0)

        def ensure_list(val) -> list:
            if isinstance(val, list):
                return val
            elif isinstance(val, tuple):
                return list(val)
            else:
                return [val]

        # figure meta
        nfigures = len(yvars)
        if not figures:
            figures = [go.Figure() for i in range(nfigures)]

        other_sweeps_list = list(sweep_settings.keys())

        try:
            other_sweeps_list.remove(xvar)
            if plot_3d:
                other_sweeps_list.remove(x2var)
        except:
            pass

        label_list = other_sweeps_list.copy()
        other_sweeps_list = [f"settings:{x}" for x in other_sweeps_list]

        # Expand "settings" column to individual columns, add "settings: " prefix
        settings_expanded = pd.json_normalize(sweep_results["settings"])
        settings_expanded = settings_expanded.rename(
            columns=lambda x: f"settings:{x}")
        sweep_results = sweep_results.drop(
            "settings", axis=1).join(settings_expanded)

        groupby = sweep_results.groupby(other_sweeps_list) if len(
            other_sweeps_list) > 0 else [(0, sweep_results)]

        # Select model input settings or filtered output as xvar depending on model type
        # Select plot mode
        if isinstance(model, MODEL_BASE):
            xvar_ = f"settings:{xvar}"
            x2var_ = f"settings:{x2var}"
            mode = "continuous"
        elif isinstance(model, DISCRETE_DATA_BASE):
            xvar_ = xvar
            x2var_ = x2var
            mode = "discrete"

        coloraxis_dict = {}
        for yvar, figure in zip(yvars, figures):
            for color_idx, (ind_var, sweep_subgroup) in enumerate(groupby):

                # Some variables may not have ncomponents data entries. Plot first and only value.
                nentries = len(sweep_subgroup[yvar].iloc[0])
                components_subset = [0] if nentries == 1 else components

                # Prepare auxiliary dataframe for 3D plots of current variable yvar (=z)
                if plot_3d and mode == "continuous":
                    pivot_df = sweep_subgroup.pivot(
                        index=x2var_, columns=xvar_, values=yvar)

                for line_idx, component in enumerate(components_subset):
                    name = f"{legend_prefix}{component}" if nentries > 1 else f"{legend_prefix}"

                    if len(label_list) > 0:
                        initial_sep_string = ', ' if name else ''
                        name += f"{initial_sep_string}{', '.join([f'{label_list[idx]}: {val}' for idx, val in enumerate(ensure_list(ind_var))])}"

                    # show_legend = name != ""
                    show_legend = True

                    # Distinguish plotting mode
                    if mode == "continuous":
                        # Distinguish plotting type (3D, 2D)
                        if plot_3d:
                            # Extract component from pivot_df
                            pivot_df_component = pivot_df.applymap(
                                lambda z: z[component])

                            # Get x, y, z values for 3D surface plot
                            x_values = pivot_df_component.columns.values
                            y_values = pivot_df_component.index.values
                            z_values = pivot_df_component.values

                            # For 3D plots we change the color of the surface based on the config_idx AND color_idx
                            # as we cannot change the "type" as we do for line plots (solid, dashed, ...)
                            color_idx_3d = color_idx + \
                                config_idx * len(groupby)

                            # Add surface
                            figure.add_trace(go.Surface(x=x_values,
                                                        y=y_values,
                                                        z=z_values,
                                                        coloraxis=f'coloraxis{color_idx_3d+1}',
                                                        name=name,
                                                        legendgroup=legend_group,
                                                        legendgrouptitle_text=legend_group,
                                                        showlegend=show_legend,
                                                        opacity=get_opacity(
                                                            line_idx)
                                                        )
                                             )

                            # Update colorscale dict
                            coloraxis_dict[f"coloraxis{color_idx_3d+1}"] = dict(
                                colorscale=get_color_3d(color_idx_3d),
                                colorbar=dict(x=1 - 0.06 * (len(groupby) - color_idx_3d + 1), thickness=20))
                        else:
                            figure.add_trace(go.Scatter(x=sweep_subgroup[xvar_], y=sweep_subgroup[yvar].apply(lambda x: x[component]),
                                                        name=name, mode="lines",
                                                        legendgroup=legend_group,
                                                        legendgrouptitle_text=legend_group,
                                                        showlegend=show_legend,
                                                        opacity=get_opacity(
                                                            line_idx),
                                                        line=dict(dash=get_linestyle(config_idx),
                                                                  color=get_color(
                                                                      color_idx),
                                                                  width=2)))
                    elif mode == "discrete":
                        # Create hovertemplate
                        # (1): Add percentage deviation columns to df_cstm
                        df_cstm = sweep_subgroup.copy()
                        cols_inputs = [
                            col for col in sweep_subgroup.columns if "settings:" in col]
                        cols_query = [col.replace("settings:", "")
                                      for col in cols_inputs]
                        cols_diff = [f"{col}_diff" for col in cols_query]
                        for var_input, var_query, var_diff in zip(cols_inputs, cols_query, cols_diff):
                            if not pd.api.types.is_bool_dtype(df_cstm[var_query]) and not pd.api.types.is_string_dtype(df_cstm[var_query]):
                                df_cstm[f'{var_query}_diff'] = 100 * (
                                    df_cstm[var_query] - df_cstm[var_input]) / (df_cstm[var_input] + 1e-6)
                            else:
                                df_cstm[f'{var_query}_diff'] = df_cstm[var_input]

                        # (2): Add required model-specific hover variables
                        cols_reqrd = model.get_required_outputs()

                        # (3): Define customdata columns and extract list of dicts for every row
                        #      Also, replace all NaNs with a string
                        cols_custom = cols_query + cols_diff + cols_reqrd
                        df_cstm.fillna('nan', inplace=True)
                        customdata = list(
                            df_cstm[cols_custom].to_dict('records'))

                        # (4): Create hovertemplate
                        hovertemplate = ""
                        for var_reqrd in cols_reqrd:
                            hovertemplate += f"<b>{var_reqrd}</b>: %{{customdata.{var_reqrd}}}<br>"
                        for var_query, var_diff in zip(cols_query, cols_diff):
                            if not pd.api.types.is_bool_dtype(df_cstm[var_query]) and not pd.api.types.is_string_dtype(df_cstm[var_query]):
                                string = f"<b>{var_query}</b>: %{{customdata.{var_query}:,.2f}} (%{{customdata.{var_diff}:,.2f}}%)<br>"
                            else:
                                string = f"<b>{var_query}</b>: %{{customdata.{var_query}}} (%{{customdata.{var_diff}}})<br>"
                            hovertemplate += string

                        if plot_3d:
                            # Get x, y, z values for 3D surface plot
                            x_values = sweep_subgroup[xvar_]
                            y_values = sweep_subgroup[x2var_]
                            z_values = sweep_subgroup[yvar].apply(
                                lambda x: x[component])

                            # For 3D plots we change the color of the surface based on the config_idx AND color_idx
                            # as we cannot change the "type" as we do for line plots (solid, dashed, ...)
                            color_idx_3d = color_idx + \
                                config_idx * len(groupby)

                            # Add surface
                            figure.add_trace(go.Scatter3d(x=x_values,
                                                          y=y_values,
                                                          z=z_values,
                                                          mode="markers",
                                                          name=name,
                                                          customdata=customdata,
                                                          hovertemplate=hovertemplate,
                                                          legendgroup=legend_group,
                                                          legendgrouptitle_text=legend_group,
                                                          showlegend=show_legend,
                                                          opacity=get_opacity(
                                                              line_idx),
                                                          marker=dict(symbol=get_markerstyle_3d(config_idx),
                                                                      color=get_color(
                                                                      color_idx),
                                                                      size=4
                                                                      )
                                                          )
                                             )
                        else:
                            figure.add_trace(go.Scatter(x=sweep_subgroup[xvar_], y=sweep_subgroup[yvar].apply(lambda x: x[component]),
                                                        name=name, mode="markers",
                                                        legendgroup=legend_group,
                                                        legendgrouptitle_text=legend_group,
                                                        showlegend=show_legend,
                                                        customdata=customdata,
                                                        hovertemplate=hovertemplate,
                                                        opacity=get_opacity(
                                                            line_idx),
                                                        marker=dict(symbol=get_markerstyle(config_idx),
                                                                    color=get_color(
                                                                    color_idx),
                                                                    size=9
                                                                    )
                                                        )
                                             )

            # Update figure layout
            if plot_3d:
                figure.update_layout(title=dict(text=title, font=dict(size=14), xref="paper", yref="container", x=0.0, y=0.97),
                                     legend=dict(
                                         groupclick="toggleitem", x=0.05, y=0.95),
                                     margin=dict(l=0, r=0, t=5, b=5),
                                     **coloraxis_dict,
                                     scene=dict(xaxis_title=xvar,
                                                yaxis_title=x2var,
                                                zaxis_title=yvar,
                                                aspectmode="manual",
                                                aspectratio=dict(
                                                    x=1, y=1, z=1),
                                                camera=dict(
                                                    eye=dict(x=1.5, y=1.8, z=0.4))
                                                ),
                                     autosize=True
                                     )
            else:
                figure.update_layout(title=dict(text=title, font=dict(size=14), xref="paper", yref="container", x=0.0, y=0.97),
                                     legend=dict(groupclick="toggleitem"),
                                     margin=dict(l=0, r=0, t=30, b=40),
                                     xaxis_title=xvar,
                                     yaxis_title=yvar)

        return figures
