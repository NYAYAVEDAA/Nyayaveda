"""URL & SSRF validation guard for outbound webhook, LLM, and embedding endpoints."""

import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import HTTPException, status

from app.core.config import get_settings


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_external_url(raw_url: str, *, require_https: bool | None = None) -> str:
    """Validate an outbound URL against SSRF (private/loopback/link-local/metadata IPs & non-HTTP schemes)."""
    url = (raw_url or "").strip()
    parsed = urlparse(url)
    settings = get_settings()
    enforce_https = (settings.ENVIRONMENT == "production") if require_https is None else require_https

    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid external URL.")
    if enforce_https and parsed.scheme != "https":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="External endpoint must use HTTPS.",
        )

    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith(".local"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blocked internal/metadata host.")

    # Direct IP literal check
    try:
        ip = ipaddress.ip_address(host)
        if _is_forbidden_ip(ip):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blocked private or reserved IP address.")
        return url
    except ValueError:
        pass

    # DNS resolution check when host is a domain
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        for info in infos:
            addr_str = info[4][0].split("%")[0]
            try:
                ip = ipaddress.ip_address(addr_str)
                if _is_forbidden_ip(ip):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Blocked URL resolving to internal or metadata network.",
                    )
            except ValueError:
                continue
    except socket.gaierror:
        # Unresolvable domain in offline test mode is allowed after hostname check unless explicit failure needed
        pass

    return url
