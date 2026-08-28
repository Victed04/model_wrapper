import argparse
import json
import glob
import subprocess
import os


## Get cmd inputs
parser = argparse.ArgumentParser()
parser.add_argument('-c','--config', help='Pipeline configuration.', required=True)

args = vars(parser.parse_args())

try:
    f = open(args['config'])
    config = json.load(f)

except:
    print('ERROR: can not load pipeline config.json')
    exit(1)


model   = config['model']
tag     = config['model_version']
scripts = config['pipeline_data'][model]['tests']


for script in scripts:

    script_path = glob.glob(os.getcwd() + '/**/' + script + '.py', recursive=True)
    if len(script_path) > 0 and os.path.exists(script_path[0]):
        subprocess.run(['/nfs/lcx_home/service-admt/.admt_int_venv/bin/python', script_path[0], "-v", tag])

exit(0)

