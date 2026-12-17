# palindrome (strings)

Human assignment: Hey, quick one — can you write solve(s) that tells me if a string is a palindrome, ignoring case and punctuation?

Spec: def solve(s): return True iff s is a palindrome ignoring case and non-alphanumeric characters.

Luna teacher (labeled teacher, never engine) lesson: Normalise first: keep alphanumeric chars, lowercase, then compare with the reverse.
