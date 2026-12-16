"""Check the stated dependencies and reconstruct the S01 task list. No database writes."""
import itertools
import json
from pathlib import Path

F = [('D', 'NL'), ('L', 'B'), ('M', 'TU'), ('DM', 'PS')]
R = set('DMNLBTUPS')


def closure(attrs, dependencies=F):
    result = set(attrs)
    while True:
        before = len(result)
        for left, right in dependencies:
            if set(left) <= result:
                result.update(right)
        if len(result) == before:
            return result


def subsets(attrs):
    for size in range(len(attrs) + 1):
        for subset in itertools.combinations(sorted(attrs), size):
            yield set(subset)


def verify():
    keys = []
    for subset in subsets(R):
        if closure(subset) == R and not any(key <= subset for key in keys):
            keys.append(subset)
    assert keys == [set('DM')]
    rest = R.copy()
    parts = []
    for name, key in [('LB', 'L'), ('DNL', 'D'), ('MTU', 'M')]:
        part = set(name)
        assert part <= rest
        rest -= part - set(key)
        assert part <= closure(part & rest)
        parts.append(part)
    assert rest == set('DMPS')
    parts.append(rest)
    projected = []
    for part in parts:
        for left in subsets(part):
            implied = closure(left) & part
            if implied - left:
                assert implied == part, (part, left, implied)
                projected.append((left, implied - left))
    assert all(set(y) <= closure(x, projected) for x, y in F)
    print('512 subsets; key DM; 3 lossless splits; dependencies preserved; 4 BCNF projections')

    data = json.loads((Path(__file__).resolve().parents[2] / 'database/sample.json')
                      .read_text(encoding='utf-8'))
    labs = {row['id']: row['name'] for row in data['labs']}
    devices = {row['id']: (row['name'], row['lab']) for row in data['devices']}
    metrics = {'temperature': ('温度', '°C'), 'humidity': ('湿度', '%')}
    expected = {(d['id'], m, d['name'], d['lab'], labs[d['lab']], *info, 60, 1)
                for d in data['devices'] for m, info in metrics.items()}
    tables = [{tuple(row[i] for i in cols) for row in expected}
              for cols in [(3, 4), (0, 2, 3), (1, 5, 6), (0, 1, 7, 8)]]
    restored = {(d, m, n, l, b, t, u, p, s)
                for (l, b), (d, n, lab), (m, t, u), (dev, met, p, s)
                in itertools.product(*tables) if l == lab and d == dev and m == met}
    assert restored == expected and len(restored) == len(devices) * len(metrics)
    print('Rows per projection:', [len(table) for table in tables],
          'reconstructed:', len(restored), 'missing/extra: 0/0')


if __name__ == '__main__':
    verify()
