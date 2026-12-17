def solve(s):
    words = s.split()
    count_dict = {}
    for word in words:
        lower_word = word.lower()
        if lower_word not in count_dict:
            count_dict[lower_word] = 1
        else:
            count_dict[lower_word] += 1
    return count_dict
