from openpyxl import load_workbook
import pandas as pd
from itertools import islice
import os


def load_excel_sheet(excel_file: str, sheet_name: str) -> pd.DataFrame:
    """Function for loading sheet_name from excel_file, returns a pandas Dataframe."""

    # Load excel file
    if os.path.exists(excel_file):
        wb = load_workbook(excel_file, data_only=True)
    else:
        raise FileNotFoundError(f'Could not find Excel file {excel_file}.')

    # Get sheet values
    if sheet_name in wb:
        data = wb[sheet_name].values
        cols = next(data)[0:]
        data = list(data)
        data = (islice(r, 0, None) for r in data)

        # Convert to dataframe
        sheet_df = pd.DataFrame(data, columns=cols)
    else:
        raise ValueError(
            f'Could not find sheet {sheet_name} in Excel file {excel_file}.')

    return sheet_df
