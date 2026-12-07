"""Patch the downloaded official evaluate.py so it never crashes on valid empty cases.

This is applied after scripts/get_data.py. It changes only two failure paths and
leaves the official performance formula untouched:

1. If no sentence passes the MWE gate, BERTScore would get an empty list and crash.
   The official formula then gives 0, so print the same PERFORMANCE block with 0.
2. If no token was changed, diversutils gets an empty graph and raises IndexError.
   Report zero entropy/variety/balance instead (our score_diversity.py does the same).

Idempotent: running it twice does nothing. Usage: python scripts/patch_evaluator.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data/sharedtask-data/par-parseme/tools/evaluate.py"

PERF_OLD = '''    # Apply mask
    predictions = list(compress(predictions, mask))'''
PERF_NEW = '''    if sum(mask) == 0:
        # Official formula with no scored sentence: 100*0/(0+len(mask)) = 0.
        print("\\n\\nPERFORMANCE :")
        print("Average f-bertscore for the current system: 0.00")
        print("Number of evaluated elements: 0")
        print(f"Number of elements with a 0 score (MWE not deleted): {len(mask)}")
        return

    # Apply mask
    predictions = list(compress(predictions, mask))'''

DIV_OLD = '''    # Create an empty diversity graph (parameters 0, 0: for init)
    graph_index = diversutils.create_empty_graph(0, 0)'''
DIV_NEW = '''    if not token_counter:
        # No word was changed: the official script crashes here. Zero diversity is
        # the honest value and matches scripts/score_diversity.py.
        return 0.0, 0.0, 0.0

    # Create an empty diversity graph (parameters 0, 0: for init)
    graph_index = diversutils.create_empty_graph(0, 0)'''


def main() -> None:
    if not PATH.exists():
        raise SystemExit(f"evaluator not found: {PATH}. Run scripts/get_data.py first.")
    text = PATH.read_text(encoding="utf-8")
    changed = False
    if "if sum(mask) == 0:" not in text and PERF_OLD in text:
        text = text.replace(PERF_OLD, PERF_NEW, 1)
        changed = True
    if "if not token_counter:" not in text and DIV_OLD in text:
        text = text.replace(DIV_OLD, DIV_NEW, 1)
        changed = True
    if changed:
        PATH.write_text(text, encoding="utf-8")
        print("patched", PATH)
    else:
        print("already patched or markers not found:", PATH)


if __name__ == "__main__":
    main()
