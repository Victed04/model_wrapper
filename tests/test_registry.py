import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_BASE import REGISTRY_URL

import logging
import requests
import json

logging.basicConfig(level=logging.INFO)


class TestModelRegistry():
    def test_wrapper_model_list(self):
        """ Test for the /wrapper_model_list API endpoint. """

        s = requests.Session()
        r = s.get(f'{REGISTRY_URL}/wrapper_model_list')

        logging.info(
            f"Available models: {json.loads(r.content.decode('utf-8'))}")

        assert r.status_code == 200, f"API endpoint /wrapper_model_list returned exit code {r.status_code}"

    def test_wrapper_model_get_versions(self):
        """ Test for the /wrapper_model_get_versions API endpoint. """

        s = requests.Session()
        r = s.get(f'{REGISTRY_URL}/wrapper_model_list')
        models = json.loads(r.content.decode('utf-8'))

        for model in models:
            r = s.get(
                f'{REGISTRY_URL}/wrapper_model_get_versions/{model}/{os.name}')

            logging.info(
                f"Available versions for {model}: {json.loads(r.content.decode('utf-8'))}")

            assert r.status_code == 200, f"API endpoint /wrapper_model_get_versions failed for model {model} and returned exit code {r.status_code}"

    def test_wrapper_model_download(self):
        """ Test for the /wrapper_model_download API endpoint. """

        s = requests.Session()
        r = s.get(f'{REGISTRY_URL}/wrapper_model_list')
        models = json.loads(r.content.decode('utf-8'))

        # Test the first model and first version in the list
        model = models[0]
        
        r = s.get(
            f'{REGISTRY_URL}/wrapper_model_get_versions/{model}/{os.name}')
        versions = json.loads(r.content.decode('utf-8'))
        version = str(list(versions.keys())[0])

        logging.info(f"Downloading full data of model {model}")
        r = requests.get(
            f'{REGISTRY_URL}/wrapper_model_download/{model}/{version}/all/{os.name}')

        assert r.status_code == 200, f"API endpoint /wrapper_model_download failed for model {model} and returned exit code {r.status_code}"
