
import pytest

from domain.clip import Clip
from domain.media_asset import MediaAsset
from uuid import UUID

from domain.effect import Effect, EffectType


@pytest.fixture
def media_asset():
    return MediaAsset("StudioCast", "video.mp4", 120.0)


# 1. Successful clip creation
def test_clip_creation(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.media_asset == media_asset
    assert clip.timeline_position == 10.0
    assert clip.source_in == 2.0
    assert clip.source_out == 8.0
    assert isinstance(clip.id, UUID)


# 2. Reject invalid media asset
def test_clip_rejects_invalid_media_asset():

    with pytest.raises(TypeError):
        Clip("video.mp4", 10.0, 2.0, 8.0)


# 3. Reject negative timeline position
def test_clip_rejects_negative_timeline_position(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, -10.0, 2.0, 8.0)


# 4. Reject string source in
def test_clip_rejects_string_source_in(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, 10.0, "2", 8.0)


# 5. Reject string source out
def test_clip_rejects_string_source_out(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, 10.0, 2.0, "8")


# 6. Reject boolean time
def test_clip_rejects_boolean_time(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, True, 2.0, 8.0)


# 7. Reject infinite time
def test_clip_rejects_infinite_time(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, float("inf"), 2.0, 8.0)


# 8. Reject NaN time
def test_clip_rejects_nan_time(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, float("nan"), 2.0, 8.0)


# 9. Check clip duration
def test_clip_duration(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.duration == 6.0


# 10. Check where the clip ends
def test_clip_timeline_end(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.timeline_end == 16.0


# 11. Allow a zero source in point
def test_clip_with_zero_source_in(media_asset):

    clip = Clip(media_asset, 10.0, 0.0, 8.0)

    assert clip.source_in == 0.0


# 12. Allow a zero timeline position
def test_clip_with_zero_timeline_position(media_asset):

    clip = Clip(media_asset, 0.0, 2.0, 8.0)

    assert clip.timeline_position == 0.0


# 13. Allow a very short clip
def test_clip_with_very_small_duration(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 2.001)

    assert clip.duration == pytest.approx(0.001)


# 14. Reject zero duration
def test_clip_rejects_zero_duration(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 5.0, 5.0)


# 15. Reject reversed source range
def test_clip_rejects_reversed_source_range(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 8.0, 2.0)


# 16. Reject source out exceeding media duration
def test_clip_rejects_source_out_exceeding_media_duration(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 2.0, 121.0)

# 17. Add an effect to a clip
def test_clip_add_effect(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type = EffectType.BLUR,
        parameters = {}
    )
    clip.add_effect(effect)

    assert effect in clip.effects
    assert len(clip.effects) == 1

# 18. Reject invalid effect
def test_clip_rejects_invalid_effect(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    with pytest.raises(TypeError):
        clip.add_effect("blur")

# 19. Reject duplicate effect id
def test_clip_rejects_duplicate_effect_id(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect_id = UUID("12345678-1234-5678-1234-567812345678")

    effect = Effect(
            effect_type = EffectType.BLUR,
            parameters = {},
            id = effect_id
        )

    clip.add_effect(effect)

    effect_1 = Effect(
                effect_type = EffectType.BLUR,
                parameters = {},
                id = effect_id
    )

    with pytest.raises(ValueError):
        clip.add_effect(effect_1)


# 20. Allow different effects on one clip
def test_clip_allows_different_effects(media_asset):

    clip = Clip(media_asset,10.0, 2.0, 8.0)

    effect = Effect(
        effect_type = EffectType.BLUR,
        parameters = {}
        )

    effect_2 = Effect(
        effect_type = EffectType.BRIGHTNESS,
        parameters = {}
    )

    clip.add_effect(effect)
    clip.add_effect(effect_2)

    assert effect in clip.effects
    assert effect_2 in clip.effects

    assert len(clip.effects) == 2

# 21. Keep clip effect lists separate
def test_clips_have_independent_effect_collections(media_asset):

    clip_a = Clip(media_asset,10.0, 2.0, 8.0)

    clip_b = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type = EffectType.BLUR,
        parameters = {}
    )

    clip_a.add_effect(effect)

    assert effect in clip_a.effects

# 22. Remove an effect from the clip
def test_clip_remove_effect(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type= EffectType.BLUR,
        parameters= {} 
    )

    clip.add_effect(effect)

    clip.remove_effect(effect)

    assert effect not in clip.effects

    assert len(clip.effects) == 0


# 23. Reject removing an effect that is not on the clip
def test_clip_remove_effect_which_does_not_exists(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type= EffectType.BLUR,
        parameters= {}
    )

    with pytest.raises(ValueError):
        clip.remove_effect(effect)


# 24. Keep other effects when one is removed
def test_clip_remove_one_effect_preserves_others(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type= EffectType.BLUR,
        parameters= {}
        )

    effect_1 = Effect(
        effect_type= EffectType.BRIGHTNESS,
        parameters= {}
    )

    effect_2 = Effect(
        effect_type= EffectType.CONTRAST,
        parameters= {}
    )

    clip.add_effect(effect)
    clip.add_effect(effect_1)
    clip.add_effect(effect_2)

    clip.remove_effect(effect_1)

    assert effect in clip.effects
    assert effect_1 not in clip.effects
    assert effect_2 in clip.effects

    assert len(clip.effects) == 2


# 25. Keep the effects list read-only
def test_clip_effects_collection_is_read_only(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    effect = Effect(
        effect_type=EffectType.BLUR,
        parameters={}
    )

    another_effect = Effect(
        effect_type=EffectType.BRIGHTNESS,
        parameters={}
    )

    clip.add_effect(effect)

    assert isinstance(clip.effects, tuple)

    with pytest.raises(AttributeError):
        clip.effects.append(another_effect)

    assert len(clip.effects) == 1
    assert effect in clip.effects
