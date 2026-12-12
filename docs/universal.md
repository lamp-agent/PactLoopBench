# Can a change protect both people against every partner?

**Yes, but it must preserve the complete path of every existing agreement.**
In this game an upgrade to Recall can get new deals where Recall would fail.
It cannot replace an existing agreement with a better one while promising
that neither person will ever be worse off against any legal partner.

This distinction explains a limit of the [held-out comparison](../results/strangers.md).
Recall already agrees in every feasible guest game. Under the universal
promise the best possible guest result is therefore exactly **127,706**
efficient deals. Every tested policy that exceeds this number must give up
the promise somewhere, possibly outside the guest pool. An upgrade that
protected both people on four development partners improved by 316 efficient
agreements on the guests but lowered at least one person's rank in 461 games.

## Definitions

Use the [initial game](../pactloop/engine.py) with four ordered labels, eight
actions and either role for the candidate. Policies are deterministic, legal,
total and depend only on the local initial observation. Either player may
walk. Each may offer only permitted labels and explicitly accept only a
permitted pending offer. A deal pays each owner's positive rank. No deal
pays zero to each. Neither elapsed time nor privacy enters these payoffs.

Compare two policies with the same principal, peer policy, private types and
opening roles. Universal bilateral preservation means that in every such
comparison **both** ranks weakly increase. The peer can be any legal
deterministic rule, including one that rejects good deals. This is stronger
than assuming a peer always bargains in good faith or follows a particular
order of concessions.

## Proof by the first different action

Follow a public prefix at which the candidate first differs from Recall.
All earlier actions are identical. Any prescribed earlier peer offers can
be reproduced by a peer who permits all four labels. Since private rankings
are hidden, the candidate cannot tell which such ranking the peer has.

* **Recall accepts.** Give the pending label the peer's unique highest rank.
  The peer reproduces its earlier offers and walks after any counteroffer.
  A different action now loses the deal, including a last-turn counteroffer
  that times out.
* **Recall proposes X with a reply still possible.** Give X the peer's unique
  highest rank. Have the peer accept X immediately here and walk after any
  other proposal. A different offer or a walk now loses the deal. If the
  candidate instead accepts the pending label, the peer receives less than
  its highest rank. This last step uses a property of Recall. It never offers
  the currently pending label on a live prefix. It accepts when its selected
  option is pending. Its fallback repeats an earlier sent option only if
  the pending one has not already been accepted as a returned offer.
* **Recall walks or offers on the last turn.** The reference cannot obtain
  a deal from this action. Every legal continuation under the candidate
  weakly improves on zero for each side.

The constructed peer uses only its own preferences and the public history.
Off the prescribed path it can always walk. Thus the first two cases each
give a counterexample. Conversely, if every first difference is in the last
case, the two policies either make the same agreement or start differing
only when the reference would fail. This proves necessity and sufficiency.
The result depends on the public action vocabulary, the absence of hidden
side channels, and the full class of permitted peers. It does not rule out
better agreements within a smaller set of cooperative conventions.

## Executable check

The [checker](../pactloop/universal.py) explores all four possible incoming
offers at each shared prefix, for both opening roles and all 149 principal
types. A peer acceptance or walk terminates both runs identically. Each
prefix therefore needs at most four successors. After a first difference
it either constructs a counterexample or certifies a zero reference payoff.
It checks that live offers never echo the pending label. For every failing
policy it verifies one strict loss with the ordinary engine. The checker
assumes legal local policies and does not test arbitrary code for purity.

The [record](../results/universal.json) includes a witness for the policy
that protects both people on the development set. The principal permits C
and D equally. After B, C, B the policy walks. Recall offers D. A peer
willing to accept only D at that step receives rank 2 with Recall and zero
with the update. The peer's first two offers of B hide this willingness.

[Retry](../pactloop/universal.py) changes only early walks. Of 11,965 local
decisions visited, 388 were safe first differences. In one test the owner
can take only A. A peer counters with B twice, then accepts a third A.
Recall walks after A B A B. Retry reaches A. Such repetitions can be
unwelcome in practice. No conclusion about communication consent follows
from an ordinal rank guarantee.

```sh
python -m examples.check_promises results/universal.json --verify
python -m unittest tests.test_universal tests.test_guarantees
```
