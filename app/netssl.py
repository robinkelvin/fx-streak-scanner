"""One TLS context for every request.

The packaged app cannot see the certificates OpenSSL looks for, so it brings certifi's. On
Windows the system's own are read as well: antivirus programs that inspect traffic add theirs.
"""

import ssl
import threading

_lock, _context = threading.Lock(), None


def make_context():
    global _context
    with _lock:
        if _context is None:
            _context = ssl.create_default_context()
            try:
                import certifi
                _context.load_verify_locations(certifi.where())
            except ImportError:
                pass                                  # plain Python: the system's certificates
        return _context
