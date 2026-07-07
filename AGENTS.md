<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan
<!-- SPECKIT END -->

## PYTHON ENVIRONMENT RULES (CRITICAL)

All Python execution, testing, package installation, linting, and FastAPI startup commands MUST use the project virtual environment located at:

    /home/emmanuel/reels/.venv

Never use system Python.

Always use one of the following patterns:

    .venv/bin/python
    .venv/bin/pip
    .venv/bin/pytest
    .venv/bin/uvicorn

Examples:

    .venv/bin/python -m unittest
    .venv/bin/python -m pytest
    .venv/bin/uvicorn run:app --reload

Before assuming dependencies are missing, verify commands are running inside the virtual environment.

