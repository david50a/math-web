import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from engine.core.chat_router import try_solve_for_chat


class TestChatEngineFirstRouter(unittest.TestCase):
    def test_math_problems_use_core_engine(self):
        cases = [
            ("Solve x^2 - 5x + 6 = 0", "math"),
            ("Find the derivative of x^3 * sin(x)", "math"),
            ("integrate x^2 from 0 to 3", "math"),
            ("Solve ODE y' + 2y = 0", "math"),
            ("det([[1, 2], [3, 4]])", "math"),
            ("Find the mean of 4, 8, 15, 16, 23, 42", "math"),
        ]
        for query, expected_domain in cases:
            with self.subTest(query=query):
                ans = try_solve_for_chat(query)
                self.assertIsNotNone(ans, f"Expected Core Engine to solve: {query}")
                self.assertEqual(ans["source"], "engine")
                self.assertEqual(ans["engine_domain"], expected_domain)
                self.assertTrue(ans["verified"])
                self.assertIn("Final Answer", ans["reply"])

    def test_physics_coding_and_logic_use_core_engine(self):
        phys = try_solve_for_chat("A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find final velocity.")
        self.assertIsNotNone(phys)
        self.assertEqual(phys["source"], "engine")
        self.assertEqual(phys["engine_domain"], "physics")
        self.assertIn("15", phys["reply"])

        coding = try_solve_for_chat("Solve Two Sum on [2, 7, 11, 15] with target = 9.")
        self.assertIsNotNone(coding)
        self.assertEqual(coding["source"], "engine")
        self.assertEqual(coding["engine_domain"], "programming")
        self.assertIn("```python", coding["reply"])

        logic = try_solve_for_chat("P -> Q, ~Q |- ~P")
        self.assertIsNotNone(logic)
        self.assertEqual(logic["source"], "engine")
        self.assertEqual(logic["engine_domain"], "logic")

    def test_conversational_and_conceptual_queries_fallback_to_ai(self):
        ai_queries = [
            "Hello!",
            "Thank you!",
            "Why did we do this step?",
            "Explain this step simpler",
            "What is a derivative?",
            "How does binary search work?",
            "Give me a study tip for my calculus exam tomorrow",
        ]
        for q in ai_queries:
            with self.subTest(query=q):
                ans = try_solve_for_chat(q)
                self.assertIsNone(ans, f"Expected AI fallback (None) for conversational query: {q}")


if __name__ == "__main__":
    unittest.main()
