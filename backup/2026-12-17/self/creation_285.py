import math

def is_perfect_square(n):
    return n == math.isqrt(n) ** 2

for i in range(100):
    if is_perfect_square(i):
        print(f'{i} is a perfect square')
    else:
        print(f'{i} is not a perfect square')