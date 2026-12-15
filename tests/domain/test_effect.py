import pytest

from uuid import UUID
from domain.effect import Effect, EffectType

# 1. Create an effect with default values
def test_effect_creation_with_default_values():

    effect = Effect(effect_type=EffectType.BLUR)
    assert effect.effect_type == EffectType.BLUR
    assert effect.enabled is True
    assert effect.parameters == {}
    assert isinstance(effect.id,UUID)

# 2. Reject invalid effect type
def test_effect_rejects_invalid_effect_type():

    with pytest.raises(TypeError):
        Effect(effect_type = "blur")

# 3. Reject invalid parameter type
def test_effect_rejects_invalid_parameter_type():

    with pytest.raises(TypeError):
        Effect(
            effect_type = EffectType.BLUR,
            parameters = "number")

# 4. Reject an invalid enabled value
def test_effect_rejects_invalid_enabeled_type():

    with pytest.raises(TypeError):

        Effect(
            effect_type = EffectType.BLUR,
            enabled="True"
        )

# 5. Reject invalid id type
def test_effect_rejects_invalid_id_type():

    with pytest.raises(TypeError):

        Effect(
            effect_type = EffectType.BLUR,
            id = "invalid-id"
        )

# 6. Reject unsupported parameters name
def test_effect_rejects_unsupported_parameters_name():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"amount" : 30}
        )

# 7. Reject a parameter with the wrong value type
def test_effect_reject_invalid_parameter_valie_type():

    with pytest.raises(TypeError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : "high"}
        )

# 8. Reject out of range value
def test_effect_reject_out_of_range_value():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : 150}
        )

# 9. Reject negative blur intensity
def test_effect_rejects_negavtive_blur_intensity():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : -12}
        )

# 10. Reject non-integer blur quality
def test_effect_non_integer_blur_quality():

    with pytest.raises(TypeError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"quality" : 3.6}
        )

# 11. Reject blur quality below the minimum
def test_effect_rejects_out_range_blur_quality_below_min():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"quality" : 0}
        )

# 12. Reject blur quality above the maximum
def test_effect_rejects_out_range_blur_quality_above_max():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"quality" : 11}
        )

# 13. Reject out of range brightness amount
def test_effect_rejects_out_of_range_brightness_amount():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BRIGHTNESS,
            parameters = {"amount" : 101}
        )

# 14. Reject negative out of range brightness amount
def test_effect_rejects_negative_out_of_range_brightness_amount():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BRIGHTNESS,
            parameters = {"amount" : -101}
        )

# 15. Reject out of range contrast amount
def test_effect_rejects_out_of_range_contrast_amount():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.CONTRAST,
            parameters = {"amount" : 101}
        )

# 16. Reject out of range contrast amount below min
def test_effect_reject_out_of_range_contrast_amount_below_min():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.CONTRAST,
            parameters = {"amount" : -103}
        )

# 17. Reject NaN parameter value
def test_rejects_nan_parameter_value():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : float("nan")}
        )
# 18. Reject infinity parameter value
def test_rejects_inf_parameter_value():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : float("inf")}
        )

# 19. Reject negative infinity parameter value
def test_rejects__negative_inf_parameter_value():

    with pytest.raises(ValueError):

        Effect(
            effect_type = EffectType.BLUR,
            parameters = {"intensity" : float("-inf")}
        )

# 20. Update an existing parameter
def test_effect_updates_exsiting_parameters():

    effect = Effect(
                effect_type = EffectType.BLUR,
                parameters = {"intensity" : 5, "quality" : 2}
            )

    effect.update_parameters({"intensity" : 8})

    assert effect.parameters ["intensity"] == 8
    assert effect.parameters ["quality"] == 2    

# 21. Add a new parameter
def test_effect_adds_new_parameter():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 5}
    )

    effect.update_parameters({"quality": 3})

    assert effect.parameters["intensity"] == 5
    assert effect.parameters["quality"] == 3

# 22. Reject non dictionary parameter updates
def test_effect_rejects_non_dictionary_parameter_updates():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 5}
    )

    with pytest.raises(TypeError, match="Changes must be a dictionary"):
        effect.update_parameters("intensity")


# 23. Reject invalid parameter update without changing existing values
def test_effect_rejects_invalid_parameter_update_without_changing_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 5}
    )

    with pytest.raises(ValueError):
        effect.update_parameters({"unknown_parameter": 10})

    assert effect.parameters == {"intensity": 5}

# 24. Reject invalid parameter value without changing existing values
def test_effect_rejects_invalid_parameter_value_without_changing_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 5}
    )

    with pytest.raises(TypeError):
        effect.update_parameters({"intensity": "high"})

    assert effect.parameters == {"intensity": 5}

# 25. Reject out of range update without changing existing values
def test_effect_rejects_out_of_range_update_without_changing_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 50}
    )

    with pytest.raises(ValueError):
        effect.update_parameters({"intensity": 150})

    assert effect.parameters == {"intensity": 50}

# 26. Reject non integer quality update without changing existing values
def test_effect_rejects_non_integer_quality_update_without_changing_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"quality": 2}
    )

    with pytest.raises(TypeError):
        effect.update_parameters({"quality": 3.5})

    assert effect.parameters == {"quality": 2}

# 27. Reject out of range quality update without changing existing values
def test_effect_rejects_out_of_range_quality_update_without_changing_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"quality": 5}
    )

    with pytest.raises(ValueError):
        effect.update_parameters({"quality": 11})

    assert effect.parameters == {"quality": 5}

# 28. Keep values after an empty update
def test_effect_empty_parameter_update_preserves_existing_values():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 50, "quality": 5}
    )

    effect.update_parameters({})

    assert effect.parameters == {"intensity": 50, "quality": 5}

# 29. Reject direct changes to parameters
def test_effect_parameters_prevent_direct_modification():

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={"intensity": 50}
    )

    with pytest.raises(TypeError):
        effect.parameters["intensity"] = 200

    assert effect.parameters["intensity"] == 50


# 30. Reject replacing the parameter values
def test_effect_prevents_parameters_reassinegment():

    effect = Effect(
        effect_type = EffectType.BLUR,
        parameters = {"intensity" : 50}
    )

    with pytest.raises(
            AttributeError,
            match = "Parameters cannot be reassigned directly"
        ):

        effect.parameters = {"intensity" : 200}

    assert effect.parameters["intensity"] == 50

