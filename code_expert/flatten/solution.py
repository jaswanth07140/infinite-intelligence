def solve(xs):
    flat_list = []
    for x in xs:
        if isinstance(x, list):
            flat_list.extend(solve(x))
        else:
            flat_list.append(x)
    return flat_list
