"""对同一批题逐题比较。字典的键是样本编号，值是答案。"""


def compare(expected, first, second):
    if not expected:
        raise ValueError("至少需要一条样本")
    if expected.keys() != first.keys() or expected.keys() != second.keys():
        raise ValueError("两次答题的编号都要与标准答案一致")

    groups = {"都对": [], "只甲对": [], "只乙对": [], "都错": []}
    for key, answer in expected.items():
        a = first[key] == answer
        b = second[key] == answer
        if a and b:
            groups["都对"].append(key)
        elif a:
            groups["只甲对"].append(key)
        elif b:
            groups["只乙对"].append(key)
        else:
            groups["都错"].append(key)
    return groups


if __name__ == "__main__":
    truth = {"a": 0, "b": 1, "c": 2, "d": 1}
    first = {"a": 0, "b": 1, "c": 1, "d": 2}
    second = {"d": 0, "c": 2, "b": 0, "a": 0}
    print(compare(truth, first, second))
