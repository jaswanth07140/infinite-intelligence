# edit_distance (algorithms)

Human assignment: Hey, can you compute Levenshtein distance? solve(a,b) = min insertions/deletions/substitutions to turn a into b.

Spec: def solve(a,b): return Levenshtein edit distance between strings a and b.

Luna teacher (labeled teacher, never engine) lesson: DP table: dp[i][j] from dp[i-1][j]+1, dp[i][j-1]+1, dp[i-1][j-1]+(chars differ).
