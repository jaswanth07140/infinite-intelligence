import random

def generate(seed="i ", n=40, temperature=1.0):
    out = seed
    for _ in range(n):
        if out[-1] not in idx:
            break
        row = W[idx[out[-1]]]
        max_val = max(row)
        exps = [math.exp(x - max_val) / temperature for x in row]
        z = sum(exps)
        probs = [e / z for e in exps]
        
        # Sample next character based on probability
        next_idx = random.choices(range(V), weights=probs, k=1)[0]
        next_char = vocab[next_idx]
        out += next_char
    return out
