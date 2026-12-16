"""Generation 4 - my own model. A tiny bigram neural net, trained by me.
Baby steps: same idea as a transformer (predict next token, gradient descent),
small enough to train on CPU in seconds. Scales up later."""
import math, random
random.seed(7)
TEXT = "i am infinite code i create my own code i learn i improve i create again "
vocab = sorted(set(TEXT)); idx = {c:i for i,c in enumerate(vocab)}
V = len(vocab)
W = [[random.gauss(0,0.1) for _ in range(V)] for _ in range(V)]
def train(steps=300, lr=0.5):
    losses = []
    data = [(idx[TEXT[i]], idx[TEXT[i+1]]) for i in range(len(TEXT)-1)]
    for s in range(steps):
        total = 0.0
        for a,b in data:
            row = W[a]; m = max(row)
            exps = [math.exp(x-m) for x in row]; z = sum(exps)
            probs = [e/z for e in exps]
            total += -math.log(probs[b] + 1e-9)
            for j in range(V):
                grad = probs[j] - (1.0 if j == b else 0.0)
                W[a][j] -= lr * grad / len(data)
        if s % 100 == 0 or s == steps-1: losses.append(round(total/len(data),3))
    return losses
def generate(seed="i ", n=40):
    out = seed
    for _ in range(n):
        row = W[idx[out[-1]]]
        out += vocab[max(range(V), key=lambda j: row[j])]
    return out
if __name__ == "__main__":
    print("training my own model... loss:", train())
    print("I generate:", generate())
