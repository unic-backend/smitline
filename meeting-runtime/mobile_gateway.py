"""Opt-in owner-only mobile interface on the public phone gateway (never the daemon API)."""
import asyncio
import hmac
import inspect
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web

from sim_transport import android_sim_only
from unic_profile import fetch_public_profile, fingerprint, merge_public_profile

OWNER = 'local'
CALL_ID = re.compile(r'call-[0-9a-f]{16}')
E164 = re.compile(r'\+[1-9][0-9]{7,14}')
TOKEN = re.compile(r'[A-Za-z0-9_-]{43,128}')
ASSETS = Path(__file__).with_name('mobile')
HEADERS = {
    'Cache-Control': 'no-store',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'X-Frame-Options': 'DENY',
    'Strict-Transport-Security': 'max-age=31536000',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
}


def config(env):
    """Fail closed: an explicit HTTPS origin, a random secret, one owner only."""
    if str(env.get('SMITLINE_REQUIRE_OWNER', '')).strip() == '1' or env.get('SMITLINE_CALL_HOOKS'):
        return None
    token = env.get('SMITLINE_MOBILE_TOKEN', '')
    origin = env.get('SMITLINE_MOBILE_ORIGIN', '').rstrip('/')
    try:
        url = urlsplit(origin)
        if not TOKEN.fullmatch(token) or url.scheme != 'https' or not url.hostname or url.username or url.password:
            return None
        if url.path or url.query or url.fragment or url.hostname in ('localhost', '127.0.0.1', '::1'):
            return None
    except (TypeError, ValueError):
        return None
    return token, origin


def reply(payload, status=200):
    return web.json_response(payload, status=status, headers=HEADERS)


def fail(message, status=422):
    return reply({'error': message}, status)


async def maybe(value):
    return await value if inspect.isawaitable(value) else value


def safe_status(env):
    """Presence checks only. This is not a provider/network test; never return credentials."""
    provider = str(env.get('SMITLINE_PHONE_PROVIDER', '')).strip().lower()
    def present(key):
        value = str(env.get(key) or '').strip()
        return bool(value and not value.startswith(('replace_', 'your_', 'example')))
    if provider not in ('twilio', 'signalwire'):
        provider = 'signalwire' if present('SIGNALWIRE_PROJECT_ID') and not present('TWILIO_ACCOUNT_SID') else 'twilio'
    fields = ('SIGNALWIRE_SPACE', 'SIGNALWIRE_PROJECT_ID', 'SIGNALWIRE_API_TOKEN', 'SIGNALWIRE_SIGNING_KEY') if provider == 'signalwire' else ('TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN')
    number = 'SIGNALWIRE_FROM_NUMBER' if provider == 'signalwire' else 'TWILIO_FROM_NUMBER'
    sim_only = android_sim_only(env)
    return {'transport': 'android-sim' if sim_only else 'cloud',
            'simAudioAvailable': False,
            'provider': provider, 'providerCredentialsPresent': all(present(k) for k in fields),
            'outboundNumberPresent': bool(E164.fullmatch(str(env.get(number) or env.get('SMITLINE_CALLER_ID') or ''))),
            'inboundNumberPresent': bool(E164.fullmatch(str(env.get(number) or ''))),
            'inboundEnabled': not sim_only and env.get('SMITLINE_ACCEPT_INBOUND') == '1',
            'ownerPhonePresent': bool(E164.fullmatch(str(env.get('SMITLINE_OWNER_PHONE') or ''))),
            'openaiKeyPresent': present('OPENAI_API_KEY')}


def phone_brief(body):
    if not isinstance(body, dict) or set(body) - {'to', 'objective', 'maxMinutes', 'confirmed'}:
        raise ValueError('Demande invalide.')
    to, objective = body.get('to'), body.get('objective')
    minutes = body.get('maxMinutes', 5)
    if body.get('confirmed') is not True or not isinstance(to, str) or not E164.fullmatch(to):
        raise ValueError('Confirmez le consentement à l’appel et saisissez un numéro international.')
    if not isinstance(objective, str) or not objective.strip() or len(objective) > 1000:
        raise ValueError('Objectif requis (1 à 1000 caractères).')
    if type(minutes) is not int or minutes not in (3, 5, 10, 15):
        raise ValueError('Durée invalide.')
    return {'channel': 'phone', 'to': to, 'objective': objective.strip(), 'maxMinutes': minutes,
            'language': 'fr', 'record': False}


def call_card(record):
    brief = record.get('brief') or {}
    return {'id': record.get('id'), 'status': record.get('status'), 'direction': record.get('direction'),
            'to': brief.get('to'), 'objective': brief.get('objective'), 'createdAt': record.get('createdAt'),
            'endReason': record.get('endReason')}


def register_mobile(app, service, environ, *, profile_fetch=fetch_public_profile):
    """A separate, restricted surface. No daemon tokens, recordings, settings or meeting routes."""
    if config(environ()) is None:
        return False

    def protect(handler, *, mutate=False):
        async def guarded(request):
            settings = config(environ())
            if not settings:
                return fail('Accès désactivé.', 404)
            token, origin = settings
            supplied = request.headers.get('Authorization', '')
            if not supplied.startswith('Bearer ') or not hmac.compare_digest(
                    supplied[7:].encode('utf-8'), token.encode('utf-8')):
                return fail('Authentification requise.', 401)
            request_origin = request.headers.get('Origin')
            if (mutate and request_origin != origin) or (request_origin and request_origin != origin):
                return fail('Origine non autorisée.', 403)
            try:
                return await handler(request)
            except KeyError:
                return fail('Appel introuvable.', 404)
            except ValueError:
                return fail('Demande invalide ou fiche indisponible.', 422)
            except Exception as error:
                # Never send raw provider exceptions, URLs, tokens or stack traces to the browser.
                status = getattr(error, 'status', 503)
                if type(status) is not int or not 400 <= status <= 599:
                    status = 503
                return fail('Action refusée ou service indisponible. Vérifiez la configuration.', status)
        return guarded

    async def body(request):
        if request.content_type != 'application/json':
            raise ValueError('JSON required')
        raw = await request.read()
        if len(raw) > 4096:
            raise ValueError('request too large')
        return json.loads(raw)

    async def select(request):
        call_id = request.match_info['callId']
        if not CALL_ID.fullmatch(call_id):
            raise KeyError(call_id)
        record = service.get(call_id, owner=OWNER)
        if record.get('channel') != 'phone':
            raise KeyError(call_id)
        return call_id, record

    async def status(_):
        return reply(safe_status(environ()))

    async def listing(_):
        calls = [call_card(r) for r in service.list(owner=OWNER, limit=200)
                 if r.get('channel') == 'phone'][:50]
        return reply({'calls': calls})

    async def detail(request):
        call_id, record = await select(request)
        events = service.events(call_id)
        lines = [{'speaker': e['data'].get('speaker'), 'text': e['data'].get('text')}
                 for e in events if e.get('type') == 'call.transcript' and isinstance(e.get('data'), dict)]
        return reply({'call': call_card(record), 'transcript': lines[-100:]})

    async def dial(request):
        if android_sim_only(environ()):
            return fail('Mode SIM : utilisez le téléphone Samsung. Les appels cloud sont désactivés.', 409)
        brief = phone_brief(await body(request))
        result = await service.create(brief)  # no request-provided owner or privileged header
        return reply({'call': call_card(result)}, 201)

    async def do_action(request):
        call_id, record = await select(request)
        action = request.match_info['action']
        if action == 'instructions':
            if record.get('status') != 'in_progress':
                return fail('L’appel n’est pas connecté.', 409)
            data = await body(request)
            if not isinstance(data, dict) or set(data) - {'text', 'silent'} or not isinstance(data.get('text'), str):
                raise ValueError('invalid guidance')
            text = data['text'].strip()
            silent = data.get('silent', False)
            if not text or len(text) > 1000 or type(silent) is not bool:
                raise ValueError('invalid guidance')
            result = await service.instruct(call_id, text, owner=OWNER, silent=silent)
            return reply({'delivered': bool(result.get('delivered'))})
        if await body(request) != {'confirmed': True}:
            raise ValueError('confirmation required')
        if action == 'transfer':
            if record.get('status') != 'in_progress':
                return fail('L’appel n’est pas connecté.', 409)
            result = await service.transfer(call_id, owner=OWNER)
            return reply({'ringing': bool(result.get('ringing')), 'transferred': bool(result.get('transferred'))})
        await service.end(call_id, owner=OWNER)
        return reply({'requested': True})

    async def preview(_):
        data = await asyncio.to_thread(profile_fetch)
        return reply({'profile': data, 'fingerprint': fingerprint(data)})

    async def sync(request):
        data = await body(request)
        if not isinstance(data, dict) or set(data) != {'confirmed', 'fingerprint'} or data['confirmed'] is not True:
            raise ValueError('confirmation required')
        public = await asyncio.to_thread(profile_fetch)
        if data['fingerprint'] != fingerprint(public):
            return fail('La fiche a changé. Affichez-la de nouveau avant de confirmer.', 409)
        profile = await maybe(service.hooks.profile(OWNER))
        merged = merge_public_profile(profile, public)
        await maybe(service.hooks.save_profile(OWNER, merged))
        return reply({'synced': True})

    def asset(name, mime):
        async def serve(_):
            if config(environ()) is None:
                return fail('Accès désactivé.', 404)
            return web.Response(body=(ASSETS / name).read_bytes(), content_type=mime, headers=HEADERS)
        return serve

    app.router.add_get('/mobile/', asset('index.html', 'text/html'))
    app.router.add_get('/mobile/app.js', asset('app.js', 'text/javascript'))
    app.router.add_get('/mobile/sim-dial.mjs', asset('sim-dial.mjs', 'text/javascript'))
    app.router.add_get('/mobile/style.css', asset('style.css', 'text/css'))
    app.router.add_get('/mobile/api/status', protect(status))
    app.router.add_get('/mobile/api/calls', protect(listing))
    app.router.add_get('/mobile/api/calls/{callId}', protect(detail))
    app.router.add_post('/mobile/api/calls', protect(dial, mutate=True))
    app.router.add_post('/mobile/api/calls/{callId}/{action:instructions|transfer|end}', protect(do_action, mutate=True))
    app.router.add_get('/mobile/api/profile', protect(preview))
    app.router.add_post('/mobile/api/profile', protect(sync, mutate=True))
    return True
