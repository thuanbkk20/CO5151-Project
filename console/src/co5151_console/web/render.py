"""Helpers every page uses: the container, rendering a template, and links / redirects under the root path.

Behind the reverse proxy the console lives under a prefix (`CONSOLE_ROOT_PATH`, "/console" on the VM): pages write
`{{ base }}/traces`, and code redirects with `redirect(request, "/traces")`.
"""

from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..container import Container


def container(request: Request) -> Container:
    return request.app.state.container


def base(request: Request) -> str:
    return request.scope.get("root_path", "") or ""


def route_path(request: Request) -> str:
    """The path inside the console, without the root path: what the routes and the sign-in rules match."""
    path, root = request.url.path, base(request)
    return path[len(root) :] or "/" if root and (path == root or path.startswith(root + "/")) else path


def redirect(request: Request, path: str) -> RedirectResponse:
    """303 to a path of the console (`/eval`), under the root path."""
    return RedirectResponse(base(request) + path, status_code=303)


def render(request: Request, template: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(request, template, context, status_code=status_code)
