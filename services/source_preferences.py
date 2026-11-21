"""Website filters only; user URLs are never fetched directly."""
import ipaddress
import re
from urllib.parse import urlparse


def valid_domain(value):
    value=value.strip().lower()
    if not value:return None
    host=urlparse(value if '://' in value else 'https://'+value).hostname or ''
    if host=='localhost' or '.' not in host:return None
    try:
        ipaddress.ip_address(host)
        return None
    except ValueError:pass
    if len(host)>253 or not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?',host):return None
    if any(not label or label.startswith('-') or label.endswith('-') for label in host.split('.')):return None
    return host
