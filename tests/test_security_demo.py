import ssl

from app.security_demo import (
    build_secure_ssl_context,
    format_echo_label,
    hash_secret_safely,
)


def test_build_secure_ssl_context() -> None:
    ctx = build_secure_ssl_context()
    assert ctx.check_hostname is True
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.minimum_version >= ssl.TLSVersion.TLSv1_2


def test_hash_secret_safely() -> None:
    digest_a = hash_secret_safely("unit-test-key-alpha", "demo-salt")
    digest_b = hash_secret_safely("unit-test-key-beta", "demo-salt")
    assert len(digest_a) == 64
    assert digest_a == hash_secret_safely("unit-test-key-alpha", "demo-salt")
    assert digest_a != digest_b


def test_format_echo_label() -> None:
    assert format_echo_label("  nutech-demo  ") == "nutech-demo"
