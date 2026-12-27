"""Does the auditor find the policies that decide a case? With the real embedding model, which runs here: no key, nothing is sent.

    EMBEDDING_MODEL=<folder or name of the model> auditor/api/.venv/bin/pytest -s eval/auditor/tests/test_policy_search.py
"""

import math
import os
import re
import sys

import pytest

import cases as tool
from conftest import REPO
from test_cases import PLAIN, rules_against


@pytest.mark.skipif("EMBEDDING_MODEL" not in os.environ, reason="needs the embedding model: set EMBEDDING_MODEL")
def test_every_policy_that_decides_a_case_is_found(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "auditor" / "api"))
    from agents.intel import NEAREST_POLICY
    from agents.policies import POLICIES
    from agents.triage import brain_triage
    from agents.utils import Embeddings
    most = int(re.findall(r"LIMIT (\d+)", NEAREST_POLICY)[0])
    model = Embeddings(os.environ["EMBEDDING_MODEL"])
    vectors = dict(zip([p.metadata["policy_id"] for p in POLICIES], model.embed_documents([p.page_content for p in POLICIES]), strict=True))
    near: dict[str, set[str]] = {}

    def nearest(term):
        """The same rule as in the database: agents/intel.py."""
        if term not in near:
            asked = model.embed_query(term)
            like = {name: sum(a * b for a, b in zip(asked, v, strict=True)) / (math.hypot(*asked) * math.hypot(*v)) for name, v in vectors.items()}
            near[term] = {name for name in sorted(like, key=like.__getitem__, reverse=True)[:most] if like[name] > 0.3}
        return near[term]

    wanted = found = shown = reviewed = 0
    missed = []
    for case in PLAIN:
        plan = brain_triage(tool.copy.deepcopy(case.record))
        if plan["status"] == "SAFE":
            continue
        got = set().union(*map(nearest, plan["search_terms"]))
        decide = set(rules_against(case.record))
        wanted, found, shown, reviewed = wanted + len(decide), found + len(decide & got), shown + len(got), reviewed + 1
        missed += [f"{case.id}: {name}" for name in sorted(decide - got)]
    print(f"\n{found} of {wanted} policies that decide a case were found, with {shown / reviewed:.1f} of {len(POLICIES)} shown on average", file=sys.stderr)
    assert missed == []
