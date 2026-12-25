"""Remediated security helpers after SonarQube Quality Gate findings.

Remediations applied for Bab 5 of the UAS report:
1. Enforce TLS 1.2+ with hostname and certificate verification enabled.
2. Replace hardcoded credential and weak MD5 hash with explicit secret + HMAC-SHA256.
3. Remove unsafe subprocess shell=True execution in favor of pure Python string handling.
"""

import hashlib
import hmac
import ssl


def build_secure_ssl_context() -> ssl.SSLContext:
    """Remediation 1: Enforce TLS 1.2+ with certificate and hostname verification."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


def hash_secret_safely(secret: str, salt: str) -> str:
    """Remediation 2: Use caller-supplied secret (no hardcoding) with HMAC-SHA256."""
    return hmac.new(
        secret.encode("utf-8"),
        salt.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def format_echo_label(label: str) -> str:
    """Remediation 3: Process text safely in Python without invoking a shell."""
    return label.strip()
