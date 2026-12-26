import pytest

from skyglide.visual_probe import decode_point


def test_visual_probe_maps_valid_normalized_point_to_image_pixels():
    assert decode_point('{"x":1000,"y":0}', 760, 480) == (759, 0)
    assert decode_point('{"not_found":true}', 760, 480) is None


@pytest.mark.parametrize("reply", [
    '{"x":1001,"y":0}', '{"x":-1,"y":500}', '{"x":true,"y":500}',
    '{"x":500,"y":500,"not_found":true}', '{"not_found":false}', 'not found',
])
def test_visual_probe_refuses_invalid_model_answers(reply):
    with pytest.raises(ValueError):
        decode_point(reply, 760, 480)
