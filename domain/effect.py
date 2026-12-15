from enum import Enum
from dataclasses import dataclass, field
from uuid import UUID, uuid4
from math import isfinite
from types import MappingProxyType
from collections.abc import Mapping

class EffectType(Enum):

    BLUR = "blur"
    BRIGHTNESS = "brightness" 
    CONTRAST = "contrast"

@dataclass
class Effect:

    effect_type : EffectType
    parameters: Mapping[str, int | float] = field(default_factory=dict)
    enabled : bool = True
    id : UUID = field( default_factory = uuid4)



    def __post_init__(self) -> None:

        if not isinstance(self.effect_type, EffectType):
            raise TypeError(" The effect_type must be EffectType member ")

        if not isinstance(self.parameters, dict):
            raise TypeError(" The parameter must be dict ")

        if type(self.enabled) is not bool:
            raise TypeError(" The enabled must be Boolean ")

        if not isinstance(self.id, UUID):
            raise TypeError(" The id must be UUID ")


        self.parameters = MappingProxyType(self.parameters.copy())

        self._validate_parameters(self.parameters)
        self._validate_parameter_values(self.parameters)


    #validating parameters 
    def _validate_parameters(self, parameters: Mapping[str, object]) -> None:

        if self.effect_type == EffectType.BLUR:
            allowed_parameters = {"intensity", "quality"}

        elif self.effect_type == EffectType.BRIGHTNESS:
            allowed_parameters = {"amount"}
            
        elif self.effect_type == EffectType.CONTRAST:
            allowed_parameters = {"amount"}

        invalid_parameters = set(parameters) - allowed_parameters

        if invalid_parameters:
            raise ValueError(
                f"Invalid parameters for {self.effect_type.value}: {invalid_parameters}"
            )


    #checking the parameter values
    def _validate_parameter_values(self, parameters: Mapping[str, object]) -> None:

        for parameter_name, value in parameters.items():

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(
                    f"{parameter_name} must be a number"
                    )

            if not isfinite(value):
                raise ValueError(
                    f"{parameter_name} must be finite"
                    )

            if self.effect_type == EffectType.BLUR and parameter_name == "intensity":

                if value < 0 or value > 100:
                    raise ValueError("Blur intensity must be between 0 and 100")

            if self.effect_type == EffectType.BLUR and parameter_name == "quality":

                if not isinstance(value, int):
                    raise TypeError("Blur quality must be an integer")
                if value < 1 or value > 10:
                    raise ValueError("Blur quality must be between 1 and 10")

            if self.effect_type == EffectType.BRIGHTNESS and parameter_name == "amount":

                if value < -100 or value > 100:
                    raise ValueError("Brightness amount must be between -100 and 100")

            if self.effect_type == EffectType.CONTRAST and parameter_name == "amount":

                if value < -100 or value > 100:
                    raise ValueError("Contrast amount must be between -100 and 100")

    def update_parameters(self, changes: dict[str, int | float]) -> None:

        if not isinstance(changes, dict):
            raise TypeError("Changes must be a dictionary")

        candidate_parameters: dict[str, int | float] = dict(self.parameters) | changes

        self._validate_parameters(candidate_parameters)
        self._validate_parameter_values(candidate_parameters)

        object.__setattr__(
            self,
            "parameters",
            MappingProxyType(candidate_parameters)
        )

    def __setattr__(self, name: str, value: object) -> None:

        if name == "parameters" and isinstance(
            getattr(self,"parameters",None),
            MappingProxyType 
            ):

            raise AttributeError(
                "Parameters cannot be reassigned directly"
            )

        object.__setattr__(self,name,value)
