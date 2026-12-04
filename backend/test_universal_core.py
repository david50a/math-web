import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from manim import config as manim_config

from engine.axiom import solve_axiom
from engine.core import domain_result_to_manim_scenes, orchestrator, tutor_manager
from engine.programming.tracer import trace_programming_execution
import video


class TestUniversalCoreEngine(unittest.TestCase):
    def test_axiom_5layers_general_math_problems(self):
        # Implicit multiplication
        r1 = solve_axiom("Solve 3x + 5 = 20")
        self.assertTrue(r1.success)
        self.assertAlmostEqual(r1.explanation.final_numeric_value, 5.0, places=3)

        # Arbitrary variable letter
        r2 = solve_axiom("Solve for y: 4y - 7 = 13")
        self.assertTrue(r2.success)
        self.assertEqual(r2.explanation.target_variable, "y")
        self.assertAlmostEqual(r2.explanation.final_numeric_value, 5.0, places=3)

        # Quadratic equation
        r3 = solve_axiom("Solve x^2 - 5x + 6 = 0")
        self.assertTrue(r3.success)
        self.assertIn(r3.explanation.final_numeric_value, (2.0, 3.0))

        # 2x2 Simultaneous system
        r4 = solve_axiom("Solve x + y = 10 and x - y = 2")
        self.assertTrue(r4.success)
        self.assertAlmostEqual(r4.reasoning_state.solved_values["x"], 6.0, places=3)
        self.assertAlmostEqual(r4.reasoning_state.solved_values["y"], 4.0, places=3)

        # Pythagorean right triangle
        r5 = solve_axiom("A right triangle has legs 3 m and 4 m. Find the hypotenuse.")
        self.assertTrue(r5.success)
        self.assertAlmostEqual(r5.explanation.final_numeric_value, 5.0, places=3)

        # Percentage discount
        r6 = solve_axiom("A jacket costs $120 with a 25% discount. What is the sale price?")
        self.assertTrue(r6.success)
        self.assertAlmostEqual(r6.explanation.final_numeric_value, 90.0, places=3)

        # Pure arithmetic expression
        r7 = solve_axiom("(12 + 8) * 3 / 4")
        self.assertTrue(r7.success)
        self.assertAlmostEqual(r7.explanation.final_numeric_value, 15.0, places=3)

    def test_orchestrator_universal_math_and_tutor(self):
        # Calculus derivative (natural language)
        d1 = orchestrator.solve("Find the derivative of x^3 * sin(x)", domain="auto", interactive=True)
        self.assertEqual(d1.domain, "math")
        self.assertTrue(d1.success)
        self.assertIn("cos", str(d1.final_answer))
        self.assertIn("tutor_session_id", d1.metadata)

        # Definite integral
        d2 = orchestrator.solve("integrate x^2 from 0 to 3", domain="auto", interactive=False)
        self.assertEqual(d2.domain, "math")
        self.assertTrue(d2.success)
        self.assertIn("9", str(d2.final_answer))

        # Limit
        d3 = orchestrator.solve("limit of sin(x)/x as x -> 0", domain="auto", interactive=False)
        self.assertEqual(d3.domain, "math")
        self.assertTrue(d3.success)
        self.assertEqual(str(d3.final_answer), "1")

        # Inequality
        d4 = orchestrator.solve("Solve 2x + 3 > 11", domain="math", interactive=False)
        self.assertTrue(d4.success)
        self.assertIn("4", str(d4.final_answer))

        # Matrix determinant & eigenvalues
        d5 = orchestrator.solve("det([[1, 2], [3, 4]])", domain="auto", interactive=False)
        self.assertEqual(d5.domain, "math")
        self.assertTrue(d5.success)
        self.assertIn("-2", str(d5.final_answer))

        d6 = orchestrator.solve("eigenvalues of [[2, 1], [1, 2]]", domain="auto", interactive=False)
        self.assertEqual(d6.domain, "math")
        self.assertTrue(d6.success)
        self.assertIn("3", str(d6.final_answer))
        self.assertIn("1", str(d6.final_answer))

        # Vector dot product
        d7 = orchestrator.solve("dot([1, 2, 3], [4, 5, 6])", domain="auto", interactive=False)
        self.assertEqual(d7.domain, "math")
        self.assertTrue(d7.success)
        self.assertIn("32", str(d7.final_answer))

        # Statistics natural language
        d8 = orchestrator.solve("Find the mean of 4, 8, 15, 16, 23, 42", domain="auto", interactive=False)
        self.assertEqual(d8.domain, "math")
        self.assertTrue(d8.success)
        self.assertIn("18", str(d8.final_answer))

        # Word problem fallback (work rate)
        d9 = orchestrator.solve(
            "Alice can paint a room in 4 hours and Bob can paint it in 6 hours. How long does it take together?",
            domain="auto",
            interactive=False,
        )
        self.assertEqual(d9.domain, "math")
        self.assertTrue(d9.success)
        self.assertAlmostEqual(d9.metadata["numeric_value"], 2.4, places=2)

    def test_programming_unseen_offline_problems(self):
        with patch("engine.programming.synthesizer._call_llm_json", return_value=None):
            prompts = [
                ("Write a Python function to compute factorial of n", 120),
                ("Write a Python function for fizzbuzz up to n", ["1", "2", "Fizz", "4", "Buzz"]),
                ("Write a Python function to find the missing number in an array", 2),
                ("Write a Python function to flatten a nested list", [1, 2, 3, 4, 5]),
                ("Write a Python function f(x) = 3*x**2 + 2", 14),
                ("write a function to find the largest word in an array", "elephant"),
                ("write a function to find the shortest word in an array", "cat"),
                ("write a function to find the longest word in a sentence", "elephant"),
                ("write a function to filter even numbers from a list", [2, 4]),
                ("write a function to reverse words in a sentence", "python from world hello"),
                ("write a function to find the longest common prefix", "fl"),
            ]
            for prompt, expected_sample in prompts:
                res = orchestrator.solve(prompt, domain="auto", interactive=False)
                self.assertEqual(res.domain, "programming", f"Wrong domain for: {prompt}")
                self.assertTrue(res.success, f"Failed for: {prompt} -> {res.steps}")
                self.assertTrue(res.verification.verified)
                self.assertEqual(res.final_answer["sample_output"], expected_sample)

    def test_physics_expanded_formulas(self):
        p1 = orchestrator.solve("A block has mass 10 kg and volume 2 m^3. Find its density.", domain="auto", interactive=False)
        self.assertEqual(p1.domain, "physics")
        self.assertTrue(p1.success)
        self.assertAlmostEqual(p1.verification.details["numeric_value"], 5.0, places=2)

        p2 = orchestrator.solve("A force of 50 N acts on an area of 2 m^2. Find the pressure.", domain="auto", interactive=False)
        self.assertEqual(p2.domain, "physics")
        self.assertTrue(p2.success)
        self.assertAlmostEqual(p2.verification.details["numeric_value"], 25.0, places=2)

        p3 = orchestrator.solve("A 5 kg object is on Earth. Calculate its weight.", domain="auto", interactive=False)
        self.assertEqual(p3.domain, "physics")
        self.assertTrue(p3.success)
        self.assertAlmostEqual(p3.verification.details["numeric_value"], 49.05, places=2)

        p4 = orchestrator.solve("A wave has frequency five Hz. Find its period.", domain="auto", interactive=False)
        self.assertEqual(p4.domain, "physics")
        self.assertTrue(p4.success)
        self.assertAlmostEqual(p4.verification.details["numeric_value"], 0.2, places=2)

    def test_logic_natural_language_and_modus_tollens(self):
        l1 = orchestrator.solve(
            "If it rains, then the street gets wet. It rains. Therefore the street gets wet.",
            domain="logic",
            interactive=False,
        )
        self.assertTrue(l1.success)
        self.assertEqual(l1.final_answer, "Valid Inference")

        l2 = orchestrator.solve(
            "If I study, then I pass. I do not pass. Therefore I do not study.",
            domain="logic",
            interactive=False,
        )
        self.assertTrue(l2.success)
        self.assertEqual(l2.final_answer, "Valid Inference")

        l3 = orchestrator.solve(
            "All humans are mortal. Zeus is not mortal. Therefore Zeus is not human.",
            domain="auto",
            interactive=False,
        )
        self.assertEqual(l3.domain, "logic")
        self.assertTrue(l3.success)
        self.assertTrue(l3.verification.verified)

        # 3-box mislabeled fruit puzzle (both auto and logic domain)
        three_boxes = (
            'Three boxes sit on a table. One contains only apples, one contains only oranges, '
            'and one contains a mix of both apples and oranges. Each box has a label: '
            '"Apples", "Oranges", and "Apples & Oranges". '
            'Every single label is wrong—none of the boxes are labeled accurately. '
            'You are allowed to reach into only one box, without looking inside, and pull out one single piece of fruit. '
            'Which box do you pick from, and how can you use that single fruit to correctly label all three boxes?'
        )
        with patch("engine.core.llm_client.call_llm_json", return_value=None):
            l4 = orchestrator.solve(three_boxes, domain="auto", interactive=True)
        self.assertEqual(l4.domain, "logic")
        self.assertTrue(l4.success)
        self.assertTrue(l4.verification.verified)
        self.assertIn("Apples & Oranges", str(l4.final_answer))
        self.assertIn("tutor_session_id", l4.metadata)

        # Generalized derangement puzzle (non-fruit labels)
        jars = (
            'Three jars sit on a shelf with labels "Red", "Blue", and "Red & Blue". '
            'Every label is wrong. You can draw one marble from one jar. Which jar should you pick?'
        )
        with patch("engine.core.llm_client.call_llm_json", return_value=None):
            l5 = orchestrator.solve(jars, domain="logic", interactive=False)
        self.assertTrue(l5.success)
        self.assertIn("Red & Blue", str(l5.final_answer))

        # Knights & Knaves SAT enumeration
        kk = 'Alice says: "Both of us are knaves." Bob says: "Alice is a knave."'
        with patch("engine.core.llm_client.call_llm_json", return_value=None):
            l6 = orchestrator.solve(kk, domain="auto", interactive=False)
        self.assertEqual(l6.domain, "logic")
        self.assertTrue(l6.success)
        self.assertIn("Alice = Liar", str(l6.final_answer))
        self.assertIn("Bob = Truth-teller", str(l6.final_answer))

    def test_video_bridge_dynamic_visuals(self):
        # Programming: should NOT hardcode [4, 1, 9, 9, 7]
        with patch("engine.programming.synthesizer._call_llm_json", return_value=None):
            fact = orchestrator.solve("Write a Python function to compute factorial of n", domain="programming", interactive=False)
        _, fact_scenes = domain_result_to_manim_scenes(fact.to_dict())
        self.assertNotEqual(fact_scenes[1]["visual_params"]["items"], [4, 1, 9, 9, 7])

        # Physics: should reflect actual density/pressure knowns rather than generic 'Start'
        dens = orchestrator.solve("A block has mass 10 kg and volume 2 m^3. Find its density.", domain="physics", interactive=False)
        _, dens_scenes = domain_result_to_manim_scenes(dens.to_dict())
        self.assertIn("10", dens_scenes[1]["visual_params"]["start_lbl"])
        self.assertIn("rho", dens_scenes[1]["visual_params"]["end_lbl"])

        # Math: should parse actual equation '4y - 7 = 13' instead of dummy '?' + 'known' = 'total'
        alg = orchestrator.solve("Solve for y: 4y - 7 = 13", domain="math", interactive=False)
        _, alg_scenes = domain_result_to_manim_scenes(alg.to_dict())
        labels = [b["label"] for b in alg_scenes[1]["visual_params"]["lhs_blocks"]]
        self.assertNotEqual(labels, ["?", "known"])

    def test_programming_tracer_and_no_code_dump(self):
        prog = orchestrator.solve(
            "Find the second-largest distinct number in an array like [4, 1, 9, 9, 7].",
            domain="programming",
            interactive=False,
        )
        tr = trace_programming_execution(prog.code, "second_largest_distinct", ([4, 1, 9, 9, 7],))
        self.assertTrue(tr["ok"])
        self.assertEqual(tr["return_value"], 7)
        self.assertGreaterEqual(len(tr["steps"]), 2)
        self.assertTrue(tr["steps"][-1]["is_return"])

        _, scenes = domain_result_to_manim_scenes(prog.to_dict())
        self.assertFalse(any("code_callout" in sc for sc in scenes))
        self.assertTrue(any("Trace Step" in str(sc.get("phase_label", "")) for sc in scenes))

    def test_math_router_multi_step_reasoning(self):
        # SymPy derivative fallback should include rule-specific breakdown
        d = orchestrator.solve("differentiate x^3 + 2*x + 5 with respect to y", domain="math", interactive=False)
        self.assertTrue(d.success)
        self.assertGreaterEqual(len(d.steps), 2)

        # SymPy quadratic equation fallback should include Move Terms & Factor steps
        eq = orchestrator.solve("Solve t^2 - 5*t + 6 = 0", domain="math", interactive=False)
        self.assertTrue(eq.success)
        self.assertGreaterEqual(len(eq.steps), 3)

    def test_core_engine_video_narration_timeline(self):
        tmp = tempfile.mkdtemp(prefix="test_core_narr_")
        try:
            narr_path = os.path.join(tmp, "narr.json")
            out_mp4 = os.path.join(tmp, "core_alg.mp4")
            old_env = {k: os.environ.get(k) for k in ("MATH_EXPR", "MATH_OP", "MATH_METHOD_ID", "MATH_NARRATION_FILE")}
            try:
                os.environ["MATH_EXPR"] = "x^2 - 5*x + 6 = 0"
                os.environ["MATH_OP"] = "algebra"
                os.environ["MATH_METHOD_ID"] = "quad-factor"
                os.environ["MATH_NARRATION_FILE"] = narr_path
                video._prepare_output(out_mp4, "low")
                manim_config.media_dir = tmp
                manim_config.output_file = "core_alg.mp4"
                scene = video.UniversalMathAnimation()
                scene.render()
            finally:
                for k, v in old_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

            self.assertTrue(os.path.exists(narr_path), "Core Engine video must emit step-by-step narration timeline.")
            with open(narr_path, "r", encoding="utf-8") as f:
                events = json.load(f)
            self.assertGreaterEqual(len(events), 3)
            self.assertTrue(any("factor" in ev["text"].lower() or "engine" in ev["text"].lower() for ev in events))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
