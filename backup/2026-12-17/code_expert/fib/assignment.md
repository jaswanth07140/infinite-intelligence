# fib (algorithms)

Human assignment: Hi! Can you code Fibonacci for me? solve(n) should give the nth Fibonacci number with fib(0)=0, and it has to stay fast for n=50.

Spec: def solve(n): return nth Fibonacci number, fib(0)=0, fib(1)=1. Must handle n=50 quickly (no exponential recursion).

Nova teacher (14B, labeled teacher - never the engine) lesson: Iterate keeping the last two values (a,b) -> (b,a+b); O(n) time, O(1) memory.
