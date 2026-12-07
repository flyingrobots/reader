"""Which vault a command uses when --root is absent (not implemented yet)."""
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[2]


def config_dir(environ=None, platform=None):
    return Path()


def record_default(vault, environ=None):
    return None


def resolve(root=None, environ=None):
    return None
