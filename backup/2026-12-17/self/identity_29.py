# trainer.py
# Generation 29 – trainer
#
# Trains the tiny bigram model from model.py and dumps the weights
# to a JSON file so they can be re‑loaded later.

import json
import math
import random
import os
from pathlib import Path

# Import the model and its constants
from model import V, vocab, W, train, generate, TEXT

# Where we’ll store the trained weights
WEIGHTS_PATH = Path(__file__).with_name("weights.json")

def dump_weights():
    """Write the global weight matrix W to weights.json."""
    # Convert the nested list of floats into a JSON‑serialisable format
    data = {
        "V": V,
        "vocab": vocab,
        "weights": W,
    }
    WEIGHTS_PATH.write_text(json.dumps(data, indent=2))
    print(f"✓ Dumped {V*V} weights to {WEIGHTS_PATH}")

def load_weights():
    """Load weights from weights.json back into the global W."""
    if not WEIGHTS_PATH.exists():
        raise FileNotFoundError(f"{WEIGHTS_PATH} does not exist. Train first!")
    data = json.loads(WEIGHTS_PATH.read_text())
    global V, vocab, W
    V = data["V"]
    vocab = data["vocab"]
    W = data["weights"]
    print(f"✓ Loaded weights from {WEIGHTS_PATH}")

def main():
    # Basic command‑line interface
    import argparse
    parser = argparse.ArgumentParser(description="Train or load the tiny bigram model.")
    parser.add_argument("--train", action="store_true", help="Run training")
    parser.add_argument("--load", action="store_true", help="Load pre‑trained weights")
    parser.add_argument("--generate", type=int, default=40, help="Generate n tokens")
    parser.add_argument("--seed", default="i ", help="Seed string for generation")
    args = parser.parse_args()

    if args.train:
        print("Training...")
        losses = train(steps=500, lr=0.3)  # You can tweak hyper‑params
        print("Training complete. Losses:", losses)
        dump_weights()
    elif args.load:
        print("Loading weights...")
        load_weights()
    else:
        # Default: generate from current in‑memory weights
        print("Generating:")
        print(generate(seed=args.seed, n=args.generate))

if __name__ == "__main__":
    main()
