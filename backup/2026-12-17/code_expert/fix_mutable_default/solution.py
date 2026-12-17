def solve(item, items=None):
    if items is None:
        return [item]
    else:
        items.append(item)
        return items
