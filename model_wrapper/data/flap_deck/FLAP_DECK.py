from typing import List
from ...DISCRETE_DATA_BASE import DISCRETE_DATA_BASE

import os


class FLAP_DECK(DISCRETE_DATA_BASE):
    """Class for handling discrete Flap Deck data."""

    def __init__(self):
        # Call the Base Ctor
        super().__init__()

        self.ncomponents = 1

        # Meta
        self.TYPE = "flap_deck"
        self.FILE_NAME = "flap_deck.csv"

    def __del__(self):
        return super().__del__()

    def get_module_path(self) -> str:
        """Path to the module."""
        return os.path.dirname(__file__)

    def get_lib_path(self, version: str) -> str:
        data_path = os.path.join(
            self.get_module_path(), f"data_src_{version}/{self.FILE_NAME}")

        return data_path

    def post_process_data(self):
        """
        Adds a new boolean column "Aerodynamic_Limits" to the dataset.

        See also:
        https://liliumaviation.atlassian.net/wiki/spaces/IPTPRO/pages/3432316941/CPC-based+Mk12+Flap+Deck+Release+18-03-2024#Aerodynamic-Operational-Limits
        """
        assert self.data is not None, "Source dataframe not loaded, please use load() first."
        assert hasattr(self.data, self.get_input_key(
            variable="rpm")), "Cannot apply aerodynamic operational limits, variable 'rpm' not found in dataset."
        assert hasattr(self.data, self.get_output_key(variable="stall_margin")
                       ), "Cannot apply aerodynamic operational limits, variable 'stall_margin' not found in dataset."
        assert hasattr(self.data, self.get_output_key(variable="Ideal Thrust Delta")
                       ), "Cannot apply aerodynamic operational limits, variable 'Ideal Thrust Delta' not found in dataset."

        rpm = self.get_input_key(variable="rpm")
        stall_margin = self.get_output_key(variable="stall_margin")
        ideal_thrust = self.get_output_key(variable="Ideal Thrust Delta")

        def aerodynamic_limits(row):
            if row[rpm] > 2000 and row[stall_margin] < 0.05:
                return False
            if row[rpm] > 5000 and row[ideal_thrust] < -0.25:
                return False
            return True

        self.data["Aerodynamic_Limits"] = self.data.apply(
            aerodynamic_limits, axis=1)

    def get_required_outputs(self) -> List:
        return super().get_required_outputs()
