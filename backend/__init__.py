"""Backend package initializer.

This file makes the ``backend`` directory a proper Python package, enabling
relative imports such as ``from ..app.db import SessionLocal`` used throughout
the test suite.  No additional runtime code is required.
"""
