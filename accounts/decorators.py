from functools import wraps
from django.core.exceptions import PermissionDenied


def role_required(*role_names):
    """
    Restrict a view to users belonging to specified Django Groups.
    Superusers always have access.
    """

    def decorator(view_func):

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            user = request.user

            if user.is_superuser:
                return view_func(request, *args, **kwargs)

            if user.groups.filter(name__in=role_names).exists():
                return view_func(request, *args, **kwargs)

            raise PermissionDenied

        return wrapper

    return decorator
