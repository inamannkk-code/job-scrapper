"""
Basic AI Processor Script — Job Scrapper Root
==============================================
Delegates execution to backend/ai_processor.py
"""
import sys
from pathlib import Path

# Add backend to sys.path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from ai_processor import main

if __name__ == "__main__":
    main()
