"""Shared route decorators."""

from functools import wraps

from routes.helpers.helpers_complete import requires_min_resources  # noqa: F401


def interaction_limit_required(interaction_type: str):
    """Decorator placeholder — enforce per-type interaction limits when configured."""

    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            return f(*args, **kwargs)

        return wrapped

    return decorator


__all__ = ["requires_min_resources", "interaction_limit_required"]
