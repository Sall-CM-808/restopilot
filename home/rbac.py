from __future__ import annotations

from functools import wraps
from typing import Callable, Iterable

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect


def role_required(roles: Iterable[str], login_url: str = "/accounts/login/") -> Callable:
    roles_set = set(roles)

    def decorator(view_func: Callable) -> Callable:
        @login_required(login_url=login_url)
        @wraps(view_func)
        def _wrapped_view(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            user = request.user
            if getattr(user, "is_superuser", False):
                return view_func(request, *args, **kwargs)

            user_role = getattr(user, "role", None)
            if user_role in roles_set:
                return view_func(request, *args, **kwargs)

            return redirect(login_url)

        return _wrapped_view

    return decorator


def superuser_required(login_url: str = "/accounts/login/") -> Callable:
    def decorator(view_func: Callable) -> Callable:
        @login_required(login_url=login_url)
        @wraps(view_func)
        def _wrapped_view(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            user = request.user
            if getattr(user, "is_superuser", False):
                return view_func(request, *args, **kwargs)
            return redirect(login_url)

        return _wrapped_view

    return decorator
