"""
Generation 4 - Improved tiny bigram neural net.
"""
import math
import random
from typing import List, Dict

TEXT = "i am infinite code i create my own code i learn i improve i create again "
vocab = sorted(set(TEXT))
idx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)

def initialize_weights():
    random.seed(42)  # Reproducible initialization
    return [[random.gauss(0, 0.1) for _ in range(V)] for _ in range(V)]

def train(steps=300, lr=0.5, w=None):
    """Train the bigram model and return losses."""
    if w is None:
        w = initialize_weights()
    
    losses = []
    # Prepare data: list of (prev_token_idx, current_token_idx)
    data = [(idx[TEXT[i]], idx[TEXT[i+1]]) for i in range(len(TEXT)-1)]
    
    for s in range(steps):
        total_loss = 0.0
        for a, b in data:
            row = w[a]
            max_val = max(row)
            # Numerical stability for softmax
            exps = [math.exp(x - max_val) for x in row]
            z = sum(exps)
            probs = [e / z for e in exps]
            
            # Cross-entropy loss
            total_loss += -math.log(probs[b] + 1e-9)
            
            # Gradient update
            for j in range(V):
                grad = probs[j] - (1.0 if j == b else 0.0)
                w[a][j] -= lr * grad / len(data)
        
        if s % 100 == 0 or s == steps - 1:
            losses.append(round(total_loss / len(data), 3))
    
    return losses, w

def generate(seed: str, n: int = 40, w=None) -> str:
    """Generate text based on the trained model."""
    if w is None:
        raise ValueError("Model weights not provided. Train the model first.")
    
    if seed and seed[-1] not in idx:
        raise ValueError(f"Seed character '{seed[-1]}' not in vocabulary.")
    
    out = seed
    current_char = seed[-1] if seed else vocab[0]
    
    for _ in range(n):
        if current_char not in idx:
            break
        row = w[idx[current_char]]
        # Find the token with the highest probability
        next_idx = max(range(V), key=lambda j: row[j])
        next_char = vocab[next_idx]
        out += next_char
        current_char = next_char
        
    return out

if __name__ == "__main__":
    print("Training...")
    losses, W = train()
    print("Losses:", losses)
    print("Generated Text:", generate(seed="i "))
