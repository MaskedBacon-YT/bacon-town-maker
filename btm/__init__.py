"""Bacon Town Maker: turn a small story file into a vertical animated video."""
import os

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "1.2"


def home(*parts):
    return os.path.join(HOME, *parts)


class Oops(Exception):
    """A problem the person can fix. The message is shown as is, so write it in plain words."""
