"""Intentional security vulnerabilities for SonarCloud Quality Gate demo.

WARNING: Do NOT use any function in this module in production.
Each function demonstrates a specific vulnerability category detected by SAST
and will be remediated in the follow-up commit for Bab 5 of the UAS report.
"""

import hashlib
import ssl
import subprocess


def build_insecure_ssl_context() -> ssl.SSLContext:
    """Kerentanan 1: Disabled TLS/SSL certificate & hostname verification."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def hash_admin_secret(salt: str) -> str:
    """Kerentanan 2: Hardcoded credential combined with weak MD5 hash."""
    password = "NuTechAdmin#2026!"
    return hashlib.md5(f"{password}:{salt}".encode()).hexdigest()


def run_shell_echo(label: str) -> str:
    """Kerentanan 3: Unsafe OS command execution via shell=True."""
    result = subprocess.run(
        f"echo {label}",
        shell=True,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()
