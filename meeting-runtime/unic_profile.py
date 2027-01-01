"""Read-only sync of the public UniC Plaquiste company card. No client or invoice data."""
import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

SOURCE = 'https://unic-plaquiste-ia.onrender.com/api/public/phone-profile'
WEBSITE = 'https://www.unicplaquiste.com/'
BEGIN, END = '[UNIC PUBLIC PROFILE]', '[/UNIC PUBLIC PROFILE]'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def clean(value, maximum, field):
    if not isinstance(value, str):
        raise ValueError('Invalid public profile: ' + field)
    value = ' '.join(value.split())
    if not value or len(value) > maximum or any(ord(ch) < 32 for ch in value):
        raise ValueError('Invalid public profile: ' + field)
    if BEGIN in value or END in value:
        raise ValueError('Invalid profile marker')
    return value


def validated(data):
    if not isinstance(data, dict) or set(data) != {'version', 'company', 'specialty', 'website'}:
        raise ValueError('Unexpected company profile fields')
    if type(data['version']) is not int or data['version'] != 1 or data['website'] != WEBSITE:
        raise ValueError('Unsupported company profile')
    company = clean(data['company'], 80, 'company')
    if company.casefold() != 'unic plaquiste':
        raise ValueError('Unexpected company')
    return {'version': 1, 'company': company, 'specialty': clean(data['specialty'], 500, 'specialty'),
            'website': WEBSITE}


def fetch_public_profile():
    """Fixed HTTPS destination, certificate validation, no redirects, strict size and fields."""
    opener = build_opener(NoRedirect())
    try:
        with opener.open(Request(SOURCE, headers={'Accept': 'application/json'}), timeout=6) as response:
            if response.geturl() != SOURCE or response.headers.get_content_type() != 'application/json':
                raise ValueError('Unexpected profile response')
            body = response.read(8193)
            if len(body) > 8192:
                raise ValueError('Profile response too large')
        return validated(json.loads(body))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError, ValueError) as exc:
        raise ValueError('La fiche publique UniC IA est indisponible ou invalide.') from exc


def fingerprint(data):
    return hashlib.sha256(json.dumps(validated(data), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def merge_public_profile(existing, data):
    """Replace only our explicitly delimited block. Preserve every other profile field."""
    data = validated(data)
    result = dict(existing)
    about = str(result.get('about') or '')
    block = f"{BEGIN}\nEntreprise : {data['company']}\nSpécialité : {data['specialty']}\nSite : {data['website']}\n{END}"
    if BEGIN in about or END in about:
        if about.count(BEGIN) != 1 or about.count(END) != 1 or about.index(BEGIN) > about.index(END):
            raise ValueError('Marqueurs de profil invalides : aucune modification effectuée.')
        start, end = about.index(BEGIN), about.index(END) + len(END)
        about = about[:start] + block + about[end:]
    else:
        about = (about.rstrip() + '\n\n' + block).strip()
    if len(about) > 2000:
        raise ValueError('Profil trop long : réduire le texte avant synchronisation.')
    result['about'] = about
    return result
