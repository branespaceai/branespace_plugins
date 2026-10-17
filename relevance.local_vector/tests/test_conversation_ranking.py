import math
import random
import unittest

from relevance_local_vector.conversation import rank_conversation, score_candidates
from relevance_local_vector.projection import Document
from relevance_local_vector.vectors import cosine_f32, unit_f32


def ref(identity):
    return {
        "authority_id": "messages/local",
        "brane_type_id": "core.message",
        "brane_id": identity,
        "version_brane_type_id": "core.message",
        "version_brane_id": identity,
    }


def doc(identity, vector):
    return Document((identity,), {"target": ref(identity)}, unit_f32(vector))


def vote(identity, direction, strength=1):
    return {
        "command": {
            "target": {
                "authority_id": "messages/local",
                "brane_id": identity,
                "version_id": identity,
            },
            "kind": "context_usefulness",
            "direction": direction,
            "strength": strength,
        }
    }


class ConversationRankingTests(unittest.TestCase):
    def test_all_focus_blocks_match_scalar_oracle_and_best_anchor(self):
        rng = random.Random(33)
        focus = tuple(
            (ref(f"focus-{i:04}"), unit_f32(tuple(rng.gauss(0, 1) for _ in range(20))))
            for i in range(260)
        )
        documents = tuple(doc(str(i), tuple(rng.gauss(0, 1) for _ in range(20))) for i in range(75))
        observed = score_candidates(documents, focus)
        for item in documents:
            expected = min(
                ((cosine_f32(item.vector, v), r) for r, v in focus),
                key=lambda pair: (-pair[0], pair[1]["brane_id"]),
            )
            self.assertEqual(observed[item.key], expected)

    def test_clipped_positive_and_negative_dot_ties_choose_earliest_anchor(self):
        a = unit_f32((0.6, 0.8))
        b = unit_f32((0.59999997, 0.8))
        for vector in (a, tuple(-x for x in a)):
            item = Document(("candidate",), {"target": ref("candidate")}, vector)
            scored = score_candidates((item,), ((ref("a"), b), (ref("b"), a)))
            self.assertEqual(scored[item.key][1]["brane_id"], "a")

    def test_population_sigma_is_independent_of_votes_and_promoted_candidates(self):
        focus = ((ref("focus"), (1.0, 0.0)),)
        documents = tuple(
            doc(str(i), vector)
            for i, vector in enumerate(((1.0, 0.0), (0.8, 0.6), (0.0, 1.0), (-1.0, 0.0)))
        )
        # A source larger than the fixed nomination target exercises ANN re-entry.
        extras = tuple(doc(f"extra-{i}", (1.0, 0.0)) for i in range(512))
        all_documents = documents + extras
        nominated = documents[:3] + extras

        def nominate(vector, count):
            return nominated[:count]

        neutral, sigma, count = rank_conversation(
            documents=all_documents, focus=focus, nominate=nominate, assessments=()
        )
        ranked, adjusted_sigma, adjusted_count = rank_conversation(
            documents=all_documents,
            focus=focus,
            nominate=nominate,
            assessments=(vote("3", 1, 3), vote("0", -1, 2)),
        )
        self.assertEqual((sigma, count), (adjusted_sigma, adjusted_count))
        self.assertNotIn("3", [item.document.key[0] for item in neutral])
        promoted = next(item for item in ranked if item.document.key == ("3",))
        self.assertAlmostEqual(promoted.priority, promoted.cosine + 1.5 * sigma)
        demoted = next(item for item in ranked if item.document.key == ("0",))
        self.assertAlmostEqual(demoted.priority, demoted.cosine - sigma)

    def test_expanded_ann_search_keeps_first_512_eligible_nominations_per_focus(self):
        focus_documents = tuple(doc(name, (1.0, 0.0)) for name in ("focus-a", "focus-b"))
        eligible = tuple(
            doc(f"candidate-{i:04}", (1.0, 0.0) if i < 512 else (-1.0, 0.0)) for i in range(1024)
        )
        documents = focus_documents + eligible
        counts = []

        def nominate(vector, count):
            counts.append(count)
            return documents[:count]

        ranked, sigma, neutral_count = rank_conversation(
            documents=documents,
            focus=tuple((item.claim_payload["target"], item.vector) for item in focus_documents),
            nominate=nominate,
            assessments=(),
        )
        self.assertEqual(counts, [512, 1024, 512, 1024])
        self.assertEqual(neutral_count, 512)
        self.assertEqual(
            {item.document.key for item in ranked}, {item.key for item in eligible[:512]}
        )
        self.assertEqual(sigma, 0.0)

    def test_zero_sigma_orders_ties_and_focus_messages_never_return(self):
        focus = ((ref("focus"), (1.0, 0.0)),)
        documents = tuple(doc(name, (1.0, 0.0)) for name in ("focus", "a", "b", "c"))
        ranked, sigma, count = rank_conversation(
            documents=documents,
            focus=focus,
            nominate=None,
            assessments=(vote("c", 1), vote("a", -1), vote("focus", 1, 3)),
        )
        self.assertEqual((sigma, count), (0, 3))
        self.assertEqual([item.document.key[0] for item in ranked], ["c", "b", "a"])
        self.assertTrue(all(math.isclose(item.priority, 1) for item in ranked))

    def test_no_length_language_or_smalltalk_rule_changes_vector_scores(self):
        documents = (doc("hi", (0.0, 1.0)), doc("你好", (1.0, 0.0)), doc("long", (-1.0, 0.0)))
        ranked, _, _ = rank_conversation(
            documents=documents, focus=((ref("focus"), (1.0, 0.0)),), nominate=None, assessments=()
        )
        self.assertEqual([item.document.key[0] for item in ranked], ["你好", "hi", "long"])


if __name__ == "__main__":
    unittest.main()
