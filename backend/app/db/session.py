"""Database engine and session management."""

from collections.abc import Generator
import socket
import struct
import time

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

_DOH_CACHE: dict[str, tuple[str, float]] = {}
_ORIG_GETADDRINFO = socket.getaddrinfo
_DNS_HOOK_INSTALLED = False


def _resolve_a_record_via_dns_fallback(hostname: str) -> str | None:
    """Resolve IPv4 A record via DNS-over-HTTPS (or 8.8.8.8 UDP) when local ISP/campus DNS refuses queries."""
    cached = _DOH_CACHE.get(hostname)
    now = time.monotonic()
    if cached and cached[1] > now:
        return cached[0]

    # 1. Try DNS-over-HTTPS (Google Public DNS)
    try:
        resp = httpx.get(
            "https://dns.google/resolve",
            params={"name": hostname, "type": "A"},
            timeout=4.0,
        )
        if resp.status_code == 200:
            for ans in resp.json().get("Answer") or []:
                if ans.get("type") == 1 and ans.get("data"):
                    ip = str(ans["data"])
                    _DOH_CACHE[hostname] = (ip, now + 60.0)
                    return ip
    except Exception:
        pass

    # 2. Try raw UDP DNS A-record query to 8.8.8.8:53
    try:
        qname = b"".join(
            bytes([len(lbl)]) + lbl.encode("ascii") for lbl in hostname.strip(".").split(".") if lbl
        ) + b"\x00"
        pkt = struct.pack("!HHHHHH", 0xBEEF, 0x0100, 1, 0, 0, 0) + qname + struct.pack("!HH", 1, 1)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.settimeout(3.0)
            udp.sendto(pkt, ("8.8.8.8", 53))
            data, _ = udp.recvfrom(1024)
        idx = 12 + len(qname) + 4
        ancount = struct.unpack("!H", data[6:8])[0]
        for _ in range(ancount):
            if idx + 12 > len(data):
                break
            if (data[idx] & 0xC0) == 0xC0:
                idx += 2
            else:
                while idx < len(data) and data[idx] != 0:
                    idx += data[idx] + 1
                idx += 1
            rtype, _rclass, _ttl, rdlen = struct.unpack("!HHIH", data[idx : idx + 10])
            idx += 10
            if rtype == 1 and rdlen == 4:
                ip = socket.inet_ntoa(data[idx : idx + 4])
                _DOH_CACHE[hostname] = (ip, now + 60.0)
                return ip
            idx += rdlen
    except Exception:
        pass
    return None


class Base(DeclarativeBase):
    """Declarative base for all NYAYAVEDA SQLAlchemy models."""


def _normalize_database_url(raw_url: str) -> tuple[str, dict]:
    """Normalize standard postgres:// URLs to pure-Python pg8000 and handle SSL query params."""
    url = raw_url.strip()
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        return url, connect_args

    if url.startswith("postgres://"):
        url = "postgresql+pg8000://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+pg8000://" + url[len("postgresql://") :]

    # pg8000 does not accept ?sslmode=require in query string; map it to ssl_context=True
    if "+pg8000" in url and "?" in url:
        base, query = url.split("?", 1)
        params = [p for p in query.split("&") if p]
        kept: list[str] = []
        for p in params:
            if p.lower().startswith("sslmode="):
                mode = p.split("=", 1)[1].lower()
                if mode in {"require", "verify-ca", "verify-full"}:
                    import ssl

                    connect_args["ssl_context"] = ssl.create_default_context()
            elif not p.lower().startswith("channel_binding="):
                kept.append(p)
        url = f"{base}?{'&'.join(kept)}" if kept else base

    return url, connect_args


def _install_neon_dns_fallback_once() -> None:
    """Install a targeted fallback for Neon hosts when local ISP/campus DNS refuses *.aws.neon.tech."""
    global _DNS_HOOK_INSTALLED
    if _DNS_HOOK_INSTALLED:
        return

    def _getaddrinfo_with_neon_fallback(host, port, family=0, type=0, proto=0, flags=0):
        try:
            return _ORIG_GETADDRINFO(host, port, family, type, proto, flags)
        except socket.gaierror:
            if isinstance(host, str) and host.endswith(".neon.tech"):
                ip = _resolve_a_record_via_dns_fallback(host)
                if ip:
                    return _ORIG_GETADDRINFO(ip, port, family, type, proto, flags)
            raise

    socket.getaddrinfo = _getaddrinfo_with_neon_fallback
    _DNS_HOOK_INSTALLED = True


def _build_engine():
    settings = get_settings()
    url, connect_args = _normalize_database_url(settings.DATABASE_URL)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args=connect_args, future=True)
    if ".neon.tech" in url:
        _install_neon_dns_fallback_once()
    return create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        pool_recycle=1800,
        pool_timeout=30,
        future=True,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
