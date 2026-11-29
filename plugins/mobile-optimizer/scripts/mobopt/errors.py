"""Errors reported to the user as one line, without a traceback."""


class OptimizerError(Exception):
    """A request cannot be carried out; the message says why and what to do."""
