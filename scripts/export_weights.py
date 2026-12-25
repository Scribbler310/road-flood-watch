"""Halve the size of the weights for a release: 16-bit numbers. The outlines must stay the same (tiny_eval.py)."""

import sys

import torch

if __name__ == "__main__":
    src, dst = sys.argv[1:]
    w = torch.load(src, map_location="cpu", weights_only=True)
    torch.save({k: v.half() if v.is_floating_point() else v for k, v in w.items()}, dst)
