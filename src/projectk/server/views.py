from __future__ import annotations

import json
import secrets
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.http import (
    FileResponse, HttpRequest, HttpResponse, HttpResponseBase, JsonResponse)
from django.views.static import serve

from ..builds import BuildError, BuildRequest
from ..export import ExportError
from ..kivy_source import Source, SourceError
from ..patch_sets import PatchSetError
from ..paths import web_root
from ..settings import SettingsError
from .workspace import current

# The page gets the token as a cookie only pages of this server send back:
# a page of another site that calls a route has none, and is turned away.
COOKIE: str = 'projectk_token'

NOT_BUILT: str = '''<!doctype html>
<meta charset="utf-8">
<title>ProjectK</title>
<body style="font: 15px/1.5 system-ui; margin: 3em">
<h1>ProjectK</h1>
<p>The page of the GUI is not built: there is no <code>{}</code>.</p>
<p>In a checkout of ProjectK, build it with
<code>uv run tools/build_gui.py</code>.</p>
'''

View = Callable[..., HttpResponseBase]


def known_host(get_response: View) -> View:
    # Middleware: a request under a name that is not this machine's is
    # refused before any route sees it (Django answers 400).
    def middleware(request: HttpRequest) -> HttpResponseBase:
        request.get_host()
        return get_response(request)
    return middleware


def index(request: HttpRequest) -> HttpResponseBase:
    page = web_root() / 'index.html'
    if not page.is_file():
        return HttpResponse(NOT_BUILT.format(page), status=503)
    response = HttpResponse(page.read_bytes(), content_type='text/html')
    response.set_cookie(
        COOKIE, current().token, httponly=True, samesite='Strict')
    response['Cache-Control'] = 'no-store'
    return response


def no_icon(request: HttpRequest) -> HttpResponseBase:
    return HttpResponse(status=204)


def asset(request: HttpRequest, path: str) -> HttpResponseBase:
    response = serve(request, path, document_root=str(web_root()))
    if isinstance(response, FileResponse):
        # Asked for again at every load, and sent again only when changed.
        response['Cache-Control'] = 'no-cache'
    return response


def api(methods: tuple[str, ...]) -> Callable[[View], View]:
    def decorate(view: View) -> View:
        @wraps(view)
        def checked(
                request: HttpRequest, *args: Any, **kwargs: Any,
        ) -> HttpResponseBase:
            token = request.COOKIES.get(COOKIE, '')
            if not secrets.compare_digest(token, current().token):
                return failure('this page is not the one projectk opened; '
                               'load it again', 403)
            if request.method not in methods:
                return failure('{} is not for {}'.format(
                    request.method, request.path), 405)
            try:
                return view(request, *args, **kwargs)
            except (BuildError, ExportError, PatchSetError, SourceError,
                    SettingsError) as error:
                return failure(str(error), 400)
        return checked
    return decorate


def failure(message: str, status: int) -> JsonResponse:
    return JsonResponse({'error': message}, status=status)


def body(request: HttpRequest) -> dict[str, Any]:
    try:
        data = json.loads(request.body or b'{}')
    except ValueError:
        raise BuildError('the request is no JSON') from None
    if not isinstance(data, dict):
        raise BuildError('the request is no JSON object')
    return data


def names(data: dict[str, Any], key: str) -> tuple[str, ...]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(
            isinstance(item, str) for item in value):
        raise BuildError('`{}` has to be a list of names'.format(key))
    return tuple(value)


def source_of(data: dict[str, Any]) -> Source:
    # `source`: {"kind": "version" | "branch" | "commit", "value": "..."}
    said = data.get('source')
    if not isinstance(said, dict):
        raise BuildError('`source` has to say the kind and the value')
    return Source(str(said.get('kind', '')), str(said.get('value', '')).strip())


@api(('GET',))
def state(request: HttpRequest) -> HttpResponseBase:
    return JsonResponse(current().state())


@api(('POST',))
def settings(request: HttpRequest) -> HttpResponseBase:
    # The state again, as it is with what was set.
    return JsonResponse(current().set_settings(body(request)))


@api(('POST',))
def preview(request: HttpRequest) -> HttpResponseBase:
    data = body(request)
    return JsonResponse(current().preview(
        source_of(data), list(names(data, 'patches')),
        # The platforms to say the build of; without them, of all.
        names(data, 'platforms') if 'platforms' in data else None))


@api(('POST',))
def export(request: HttpRequest) -> HttpResponseBase:
    data = body(request)
    return JsonResponse(current().export(
        source_of(data), list(names(data, 'patches'))))


@api(('POST',))
def start(request: HttpRequest) -> HttpResponseBase:
    data = body(request)
    job = current().start(BuildRequest(
        source=source_of(data),
        patches=names(data, 'patches'),
        platforms=names(data, 'platforms'),
        pythons=names(data, 'pythons')))
    return JsonResponse({'build': job.number})


@api(('GET',))
def build(request: HttpRequest, number: int) -> HttpResponseBase:
    job = current().job(number)
    if job is None:
        return failure('there is no build {}'.format(number), 404)
    try:
        after = max(0, int(request.GET.get('after', '0')))
    except ValueError:
        after = 0
    lines = job.lines(after)
    return JsonResponse({
        'build': job.number,
        'status': job.status,
        'error': job.error,
        # What it was asked to build, for a page that did not ask for it.
        'order': {
            'source': {'kind': job.request.source.kind,
                       'value': job.request.source.value},
            'patches': list(job.request.patches),
            'platforms': list(job.request.platforms),
            'pythons': list(job.request.pythons),
        },
        'wheels': job.wheels,
        'lines': lines,
        # What to ask for next time: the lines after these.
        'next': after + len(lines),
    })


@api(('POST',))
def cancel(request: HttpRequest, number: int) -> HttpResponseBase:
    job = current().job(number)
    if job is None:
        return failure('there is no build {}'.format(number), 404)
    job.cancel()
    return JsonResponse({'build': job.number})


@api(('GET',))
def wheels(request: HttpRequest) -> HttpResponseBase:
    return JsonResponse({'wheels': current().wheels()})
