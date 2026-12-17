# matrix_transpose (data)

Human assignment: Hey, solve(m) to transpose a matrix please: [[1,2,3],[4,5,6]] -> [[1,4],[2,5],[3,6]]. Empty matrix gives [].

Spec: def solve(m): return transpose of matrix m (list of lists); solve([])==[].

Luna teacher (labeled teacher, never engine) lesson: New row j is column j of the original: [[row[j] for row in m] for j in range(len(m[0]))], guard empty.
