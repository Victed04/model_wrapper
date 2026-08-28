import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
print('H-3')
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
from model_wrapper.Sweep import Sweep

print('H-2')
# Create State of Charge model object and list available versions
soc = MODEL_FACTORY.create(type="soc")

# retrieving which models are available 
soc.get_model_versions()
print('H-1')
# Load specific model version
soc.load_library(version="1.3")

# Define sweep parameters and run model sweep
# Sweep results are returned as a pandas dataframe

# Run multi sweep
sweep = {
    "U": {"min": 2.5, "max": 4.2, "step": 0.01}
}

output_vars = ['SoC']

df = Sweep.run_sweeps(model=soc, sweep_settings=sweep, output_vars=output_vars)

# Adding target SoC as per reading the model
df['target'] = df.apply(lambda x: [(x['settings']['U'] - 2.5) * 100.0 / 1.7], axis=1)


figures = Sweep.plot_sweeps(model = soc, sweep_results=df, xvar="U",
                            yvars=output_vars + ['target'], legend_prefix="",
                            title="", component=0, ncomponents=soc.ncomponents, sweep_settings=sweep)

for name, figure in zip(output_vars + ['target'], figures):
    figure.write_image(f"soc_model_{name}.png")