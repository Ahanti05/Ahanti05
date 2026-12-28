import unittest
import xml.dom.minidom

from game import EDGES, NODES, PATCHABLE, attacker_options, draw, game_section, new_state, play


def best_odds(held, patched):
    """Chance of winning with perfect play against a random shortest-path attacker."""
    best = 0
    for node in PATCHABLE:
        if node in held or node in patched:
            continue
        state = {"held": held, "patched": patched + [node]}
        options = attacker_options(state)
        if not options:
            return 1
        odds = sum(0 if t == "db" else best_odds(held + [t], patched + [node]) for t in options)
        best = max(best, odds / len(options))
    return best


class GameTest(unittest.TestCase):
    def test_map_is_valid(self):
        self.assertTrue(all(a in NODES and b in NODES for a, b in EDGES))

    def test_careful_play_can_always_win(self):
        self.assertEqual(best_odds(["internet"], []), 1)

    def test_careless_play_loses(self):
        state = new_state()
        for node in ("mail", "laptop", "files"):
            play(state, node, "tester", choose=lambda o: o[0])
        self.assertEqual((state["wins"], state["losses"]), (0, 1))
        self.assertEqual((state["held"], state["patched"]), (["internet"], []))

    def test_invalid_moves_change_nothing(self):
        state = new_state()
        play(state, "app", "tester", choose=lambda o: o[0])
        turn = state["turn"]
        for node in ("app", "db", "internet", "nothing", state["held"][-1]):
            play(state, node, "tester")
        self.assertEqual(state["turn"], turn)

    def test_output_renders(self):
        state = new_state()
        play(state, "build", "tester")
        xml.dom.minidom.parseString(draw(state))
        self.assertNotIn("patch%3A+build", game_section(state))


if __name__ == "__main__":
    unittest.main()
