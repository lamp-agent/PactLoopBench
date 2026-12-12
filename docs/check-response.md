# Checking the response optima

From a checkout with Python 3.10 or later, run the following command.

```sh
python -m examples.check_response results/strangers.json
```

The checker uses only the standard library and the seven published partner
policies. It verifies the guest file against its SHA-256 commitment before
importing it. It prints the verified objective totals as JSON and exits with
a nonzero status on a mismatch. Run the small tests with
`python -m unittest tests.test_check_response`.

## What the check establishes

Each side has 149 equally weighted ordinal types. A type assigns zero to
forbidden options and consecutive positive ranks to permitted options, with
ties allowed. The checker solves both seats separately. It evaluates two
settings in each pool.

* **refit** chooses one plan for all the partners in the pool. Every partner
  has equal weight. A particular partner can fare worse under this plan.
* **identified** chooses a separate plan for each known partner policy.
  The partner's private type remains hidden.

The checker constructs a tree of public offers in breadth-first order.
Each node lists the partner policies and private types still consistent with
the offers. At a partner turn, deterministic moves split that list. At our
turn, one action must apply to the whole list. Working backwards from turn
eight, the checker sums the values of disjoint partner branches and maximizes
over legal local actions. This covers all decisions available from the acting
party's own type, seat and public history.

The objective prioritizes efficient deals, all deals, own top compatible
choices, partner top compatible choices, then fewer actions. The checker packs
these counts into one integer, using unused turns for the final digit. The
radix exceeds the maximum total number of turns, so no lower priority can
override a higher one. A scan down the owner's rank levels finds the Pareto
frontier while preserving ties.

The checker replays the selected actions for every ordered pair. It verifies
nine reachable plan hashes, transcript hashes and all five objective counts
by seat and partner, then checks pooled totals. These checks cover the two
optimized rows. Other candidate strategies, comparisons to recall and separate
failure diagnostics fall outside this check.
