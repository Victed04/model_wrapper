from .BASE import BASE

from typing import Union


class MODEL_FACTORY():
    """
    Factory for instantiating objects of type BASE.

    To create a model object simply call the static method:

        flap_internal_aero = MODEL_FACTORY.create(type="flap_internal_aero")
        wffp = MODEL_FACTORY.create(type="wffp)

    """
    # List of available models
    # fmt: off
    model_base_types = ["flap_internal_aero", "flap_internal_aero_lilipace", "flap_aero", "engine_deck", "vam", "lilipace_eps", "soc"]
    data_base_types  = ["wffp", "flap_deck", "fbfp"]

    available_models = model_base_types + data_base_types
    # fmt: on

    @staticmethod
    def create(type: str) -> Union[BASE]:
        if type in MODEL_FACTORY.available_models:
            # MODEL_BASE
            if type == "flap_internal_aero":
                from .models.flap_internal_aero.FLAP_INTERNAL_AERO import FLAP_INTERNAL_AERO
                return FLAP_INTERNAL_AERO()
            if type == "flap_internal_aero_lilipace":
                from .models.flap_internal_aero_lilipace.FLAP_INTERNAL_AERO_LILIPACE import FLAP_INTERNAL_AERO_LILIPACE
                return FLAP_INTERNAL_AERO_LILIPACE()
            elif type == "flap_aero":
                from .models.flap_aero.FLAP_AERO import FLAP_AERO
                return FLAP_AERO()
            elif type == "engine_deck":
                from .models.engine_deck.ENGINE_DECK import ENGINE_DECK
                return ENGINE_DECK()
            elif type == "vam":
                from .models.vam.VAM import VAM
                return VAM()
            elif type == "lilipace_eps":
                from .models.lilipace_eps.LILIPACE_EPS import LILIPACE_EPS
                return LILIPACE_EPS()
            elif type == "soc":
                from .models.soc.SOC import SOC
                return SOC()
            # DISCRETE_DATA_BASE
            elif type == "wffp":
                from .data.wffp.WFFP import WFFP
                return WFFP()
            elif type == "flap_deck":
                from .data.flap_deck.FLAP_DECK import FLAP_DECK
                return FLAP_DECK()
            elif type == "fbfp":
                from .data.fbfp.FBFP import FBFP
                return FBFP()
        else:
            raise ValueError(
                f"Model type {type} is not valid. Available models are: {MODEL_FACTORY.available_models}")
