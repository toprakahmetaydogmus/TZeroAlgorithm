"""Compatibility entry point for the disabled Windows self-updater."""


def check_on_startup():
    """Continue startup without an update check or installation."""
    return False
