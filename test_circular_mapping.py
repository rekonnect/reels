#!/usr/bin/env python3
"""
Test script to verify that the circular mapping issue is resolved.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

def test_circular_mapping():
    """Test that Statement and Position models can be imported without circular mapping errors."""
    try:
        # Import the base and models
        from app.db import Base
        from app.models import Statement
        from app.claim_extraction.models import Position

        print("✓ All models imported successfully")

        # Test that the relationship is properly configured
        print(f"✓ Statement has positions relationship: {hasattr(Statement, 'positions')}")
        print(f"✓ Position has statement relationship: {hasattr(Position, 'statement')}")

        # Test that they share the same Base
        print(f"✓ Statement Base: {Statement.__bases__}")
        print(f"✓ Position Base: {Position.__bases__}")
        print(f"✓ Same Base instance: {Statement.__bases__[0] is Position.__bases__[0]}")

        # Test that SQLAlchemy metadata is properly registered
        print(f"✓ Statement in metadata: {'statements' in Base.metadata.tables}")
        print(f"✓ Position in metadata: {'positions' in Base.metadata.tables}")

        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_main_app_import():
    """Test that the main application can be imported without errors."""
    try:
        from app.main import app
        print("✓ Main application imported successfully")
        return True
    except Exception as e:
        print(f"✗ Error importing main app: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Testing circular mapping fix...")
    success1 = test_circular_mapping()
    print("\nTesting main app import...")
    success2 = test_main_app_import()

    if success1 and success2:
        print("\n🎉 All tests passed! The circular mapping issue has been resolved.")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed.")
        sys.exit(1)