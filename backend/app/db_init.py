#!/usr/bin/env python3

from .db import Base, engine

# Initialize database tables when module is imported
if __name__ == "__main__":
    Base.metadata.create_all(engine)
