import ssl

from app.security_demo import (
    build_insecure_ssl_context,
    hash_admin_secret,
    run_shell_echo,
)


def test_build_insecure_ssl_context() -> None:
    ctx = build_insecure_ssl_context()
    assert ctx.check_hostname is False
    assert ctx.verify_mode == ssl.CERT_NONE


def test_hash_admin_secret() -> None:
    digest = hash_admin_secret("demo-salt")
    assert len(digest) == 32


def test_run_shell_echo() -> None:
    assert run_shell_echo("nutech-demo") == "nutech-demo"
