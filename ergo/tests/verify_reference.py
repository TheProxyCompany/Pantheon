"""Check SDK prompt fixtures against Hub 6c3135eb and Transformers d4392ff3 offline.

The released template keeps tool schema enums and uses compact JSON. The six
Transformers tool-definition fixtures use a different rendering; those vectors
are kept for comparison, not used to format prompts for the released weights.
"""

import argparse
import hashlib
import json
from pathlib import Path

from transformers import ErgoTokenizer


def verify(hub, reference):
    for path, digest in (
        (reference, "ff7c2827b67d00299279db15e55e83d5cdb6ee9eb7defadc904ed4b1a7b83b42"),
        (
            hub / "chat_template.jinja",
            "e97f1384e4a5379843a16a329a5eb049e1ee51d4018525bd96685cfe389e871a",
        ),
        (
            hub / "tokenizer.json",
            "c93b11a3d64e1cd925d2264178fce1741f31bf44d20ee1f2259ea2bdd01f8282",
        ),
    ):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path
    tokenizer = ErgoTokenizer.from_pretrained(hub, local_files_only=True)
    cases = json.loads(Path(__file__).with_name("chat_format.json").read_text())
    upstream = json.loads(reference.read_text())["prompts"]
    differences = 0
    for case, original in zip(cases, upstream, strict=True):
        assert all(case[key] == original[key] for key in ("name", "messages", "tools"))
        kwargs = dict(
            original["kwargs"],
            tools=original["tools"],
            chat_template=(hub / "chat_template.jinja").read_text(),
        )
        text = tokenizer.apply_chat_template(
            original["messages"], tokenize=False, **kwargs
        )
        ids = tokenizer.apply_chat_template(original["messages"], **kwargs)["input_ids"]
        assert case["rendered"] == text and case["hub_ids"] == ids, case["name"]
        assert case["transformers_ids"] == original["input_ids"], case["name"]
        diverges = ids != original["input_ids"]
        assert diverges == bool(original["tools"]), case["name"]
        differences += diverges
    assert len(cases) == 13 and differences == 6
    print(
        "13/13 Hub prompts and token vectors; 7/13 Transformers vectors; 6 tool-definition divergences"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hub", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    verify(args.hub, args.reference)
