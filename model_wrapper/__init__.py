from importlib.metadata import version, PackageNotFoundError
import os

# print loaded version and (if embedded) print if it's a local checked out version.
try:
    __version__ = version("model_wrapper")
except PackageNotFoundError:
    __version__ = "unknown"

package_path = os.path.dirname(__file__)
if ( ('.venv' in package_path) or ('.env' in package_path) ):
    print(f"Loaded release model_wrapper version {__version__} from {package_path}")
else:
    print(f"Loaded LOCAL model_wrapper version {__version__} from {package_path}")

if __name__ == "__main__":
    pass