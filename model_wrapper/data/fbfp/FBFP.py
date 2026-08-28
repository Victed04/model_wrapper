from typing import List
from ...DISCRETE_DATA_BASE import DISCRETE_DATA_BASE

import os


class FBFP(DISCRETE_DATA_BASE):
    """Class for handling discrete Full Body Full Propulsion data."""

    def __init__(self):
        # Call the Base Ctor
        super().__init__()

        self.ncomponents = 1

        # Meta
        self.TYPE = "fbfp"
        self.FILE_NAME = "fbfp.csv"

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
        pass

    def get_required_outputs(self) -> List:
        return ["RunID", "EngineID"]
