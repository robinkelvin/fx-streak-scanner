#!/usr/bin/env python3
"""
Shared TLS context.

A PyInstaller-frozen app has no access to the system CA store, so
``ssl.create_default_context()`` fails every HTTPS request with
``CERTIFICATE_VERIFY_FAILED``. We ship ``certifi`` and point the context at its
CA bundle; in a normal (non-frozen) Python run certifi is optional and we fall
back to the system defaults.
"""

import ssl

_CTX = None


def make_context():
    global _CTX
    if _CTX is not None:
        return _CTX
    try:
        import certifi
        _CTX = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        _CTX = ssl.create_default_context()
    return _CTX
