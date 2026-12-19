"""Prediction subprocess. Only the unlabelled stream is passed in."""
from pathlib import Path
import sys

from .run import predict

if __name__ == "__main__":
    _, inputs, output = sys.argv
    predict(Path(inputs), Path(output))
