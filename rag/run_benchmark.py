"""Simple benchmark runner to avoid OpenMP conflicts."""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# Now import and run
from rag.scripts.benchmark_system import main

if __name__ == "__main__":
    main()
