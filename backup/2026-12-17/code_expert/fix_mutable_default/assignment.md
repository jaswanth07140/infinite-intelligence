# fix_mutable_default (debugging)

Human assignment: Hey, this bug bites me: def add_item(item, items=[]): items.append(item); return items — calls leak into each other. Can you write a fixed solve(item, items=None) that appends and returns the list, starting fresh when items is None?

Spec: def solve(item, items=None): if items is None start a new list; append item; return the list. Repeated calls with no list must not share state.

Luna teacher (labeled teacher, never engine) lesson: Mutable defaults are created once and shared; use None as the sentinel and create the list inside.
