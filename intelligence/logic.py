"""Safe symbolic predicate evaluation; no eval/exec of model output."""
from collections.abc import Mapping
from .models import Condition, Effect, Scalar


def same_value(left: Scalar, right: Scalar) -> bool:
    # Python's True == 1 is not an acceptable symbolic match.
    return type(left) is type(right) and left == right


def holds(condition: Condition, values: Mapping[str, Scalar]) -> bool:
    if condition.fact not in values or values[condition.fact] is None:
        return False
    if condition.operator == "exists":
        return True
    if condition.operator == "equals":
        return same_value(values[condition.fact], condition.value)
    return not same_value(values[condition.fact], condition.value)


def holds_all(conditions, values) -> bool:
    return all(holds(c, values) for c in conditions)


def predict(values: Mapping[str, Scalar], effects: tuple[Effect, ...], *,
            invalidates: tuple[str, ...] = ()) -> dict[str, Scalar]:
    # Predicted facts are for search only; never write these as observed facts.
    return {**{k: v for k, v in values.items() if k not in invalidates},
            **{effect.fact: effect.value for effect in effects}}
