from setuptools import setup

setup(
    name='model_wrapper',
    version='1.2.2',
    description='Model Wrapper Library to handle different Simulink models.',
    author='Vito Pasquariello',
    author_email='vito.pasquariello@lilium.com',
    packages=['model_wrapper'],
    install_requires=['numpy', 'scipy', 'pandas',
                      'requests', 'clang==5', 'matplotlib', 'plotly', 'paramiko', 'openpyxl', 'tqdm'],
    include_package_data=True,
)
