#!/usr/bin/env python3
"""Command-line validator for published Google Forms responder URLs.

Cyber-security scripting demo: strict host/path allowlisting avoids accepting
arbitrary remote URLs into the exam iframe.
"""
import argparse
import re
from urllib.parse import urlsplit

PATTERN = re.compile(r"/forms/(?:u/\d+/)?d/(?:e/)?[A-Za-z0-9_-]+/viewform$")


def validate(url: str) -> tuple[bool, str]:
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return False, "Malformed URL"
    if parsed.scheme != "https" or parsed.hostname != "docs.google.com":
        return False, "Only HTTPS docs.google.com URLs are accepted"
    try:
        port = parsed.port
    except ValueError:
        return False, "Malformed port"
    if parsed.username or parsed.password or port not in (None, 443):
        return False, "Unsupported authority / port"
    if not PATTERN.fullmatch(parsed.path.rstrip("/")):
        return False, "Expected a responder path ending in /viewform (not /edit)"
    return True, "Responder URL format looks valid"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate a Google Forms responder link")
    parser.add_argument("url", help="Published Google Forms responder URL")
    args = parser.parse_args()
    valid, message = validate(args.url)
    print(("[PASS] " if valid else "[REJECT] ") + message)
    raise SystemExit(0 if valid else 1)
