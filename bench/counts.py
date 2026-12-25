"""Instructions per call from steps/counts.sh's lines, each `CASE LIBRARY IR ANSWER IR ANSWER IR
ANSWER` for 200, 400 and 600 calls. Prints one line per case and library with its ratio to
prost and upb; exits 1 when two libraries answer a case differently."""
import sys

STEP = 200


def main():
    rows, answers = {}, {}
    for line in sys.stdin:
        case, library, *rest = line.split()
        ir, got = [int(n) for n in rest[::2]], rest[1::2]
        rows[case, library] = (ir[1] - ir[0]) / STEP, (ir[2] - ir[1]) / STEP
        answers.setdefault(case.split('/')[0], {})[case, library] = got
    if not rows:
        sys.exit('no counts')
    for (case, library), (first, second) in rows.items():
        spread = abs(first - second) / second
        ratios = [f'{second / rows[case, other][1]:.2f}x {other}' for other in ('prost', 'upb')
                  if library == 'cinch-protobuf' and (case, other) in rows]
        print(f'count {case} {library}: {second:,.0f} instructions a call (first difference {first:,.0f}'
              f'{", MORE THAN 1% APART" if spread > 0.01 else ""})', *ratios)
    differ = [kind for kind, by in answers.items() if len({tuple(got) for got in by.values()}) > 1]
    if differ:
        sys.exit(f'the libraries answer differently: {", ".join(differ)}: {answers}')
    print('every library gave the same answers')


if __name__ == '__main__':
    main()
