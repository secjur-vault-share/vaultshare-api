from enum import IntEnum


class PermissionLevel(IntEnum):
    """
    IntEnum so that comparison operators work for hierarchy checks.
    VIEWER < EDITOR < OWNER.
    """

    VIEWER = 10
    EDITOR = 20
    OWNER = 30
