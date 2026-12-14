"""Management commands for Moon Mining."""


def get_input(text):
    """Wrap input to enable patching in tests."""
    return input(text)
