import os
import sys
import tempfile
import shutil
import unittest
from unittest.mock import patch

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import HTTPException
from starlette.requests import Request
from engine.core import domain_result_to_manim_scenes, orchestrator, tutor_manager
from engine.programming.runner import validate_safe_python_ast
from engine.logic import validate_user_proof_step
import main
import video


class TestAxiomMultiDomain(unittest.TestCase):
    # ── Phase 1: Programming MVP ───────────────────────────────────────────────
    def test_programming_second_largest_and_tutor(self):
        res = orchestrator.solve(
            "Find the second-largest distinct number in an array like [4, 1, 9, 9, 7].",
            domain="auto",
            interactive=True,
        )
        self.assertEqual(res.domain, "programming")
        self.assertTrue(res.success)
        self.assertTrue(res.verification.verified)
        self.assertEqual(res.complexity["time"], "O(n)")
        self.assertEqual(res.complexity["space"], "O(1)")
        self.assertIn("def second_largest_distinct", res.code)

        sid = res.metadata.get("tutor_session_id")
        self.assertIsNotNone(sid)
        # Wrong answer ("yes sort") should fail and give hint
        wrong = tutor_manager.evaluate_response(sid, "Yes sort the array first")
        self.assertFalse(wrong["correct"])
        self.assertFalse(wrong["completed"])
        # Correct reasoning ("no, track first and second in one pass") should pass
        right = tutor_manager.evaluate_response(sid, "No, track first and second in one pass")
        self.assertTrue(right["correct"])
        self.assertTrue(right["completed"])

    def test_programming_other_patterns(self):
        prompts = [
            "Solve Two Sum for [2, 7, 11, 15] with target = 9",
            "Find maximum subarray sum using Kadane's algorithm",
            "Sliding window maximum sum of subarray of size k",
            "Check if a string is a valid palindrome",
            "Check valid parentheses using a stack",
            "Implement binary search on a sorted array",
            "Check if a number is prime",
            "Compute nth Fibonacci number",
            "Merge two sorted arrays using two pointers",
            "Compute gcd using Euclid's algorithm",
            "Solve climbing stairs with 1 or 2 steps",
            "Find longest substring without repeating characters",
            "Merge overlapping intervals",
            "Find top k frequent elements",
        ]
        for p in prompts:
            res = orchestrator.solve(p, domain="programming", interactive=False)
            self.assertTrue(res.success, f"Failed for prompt: {p} -> {res.verification}")
            self.assertTrue(res.verification.verified, f"Unverified for prompt: {p}")

    def test_programming_custom_ai_synthesizer_and_security(self):
        mock_valid = {
            "title": "Product of Array Elements",
            "function_name": "product_all",
            "params": ["nums"],
            "return_type": "int",
            "pattern_name": "Linear Accumulator",
            "approach_summary": "Multiply all numbers starting from 1.",
            "rejected_naive": "Recursive slicing uses extra memory.",
            "invariants": ["acc holds product of prefix"],
            "steps_outline": ["Initialize acc = 1", "Multiply each item"],
            "expected_time": "O(n)",
            "expected_space": "O(1)",
            "code": "def product_all(nums):\n    acc = 1\n    for x in nums:\n        acc *= x\n    return acc\n",
            "test_cases": [
                {"inputs": [[2, 3, 4]], "expected": 24, "label": "standard"},
                {"inputs": [[]], "expected": 1, "label": "empty"},
            ],
            "checkpoint_prompt": "What should the accumulator start at?",
            "checkpoint_expected": ["1", "one"],
            "checkpoint_choices": ["1", "0"],
            "checkpoint_hint": "Multiplicative identity",
            "checkpoint_reveal": "Start at 1.",
        }
        with patch("engine.programming.synthesizer._call_llm_json", return_value=mock_valid):
            res = orchestrator.solve("Write a custom function to multiply all elements", domain="programming", interactive=False)
            self.assertTrue(res.success)
            self.assertTrue(res.verification.verified)

        mock_unsafe = dict(mock_valid)
        mock_unsafe["code"] = "import os\ndef product_all(nums):\n    return 0\n"
        with patch("engine.programming.synthesizer._call_llm_json", return_value=mock_unsafe):
            bad_res = orchestrator.solve("Write a custom function to multiply all elements", domain="programming", interactive=False)
            self.assertFalse(bad_res.success)
            self.assertTrue(bad_res.verification.details["security_blocked"])

    def test_programming_ast_sandbox_blocks_unsafe_code(self):
        for bad_code in (
            "import os\ndef f(): return os.getcwd()",
            "def f(x): return eval(x)",
            "def f(x): return x.__class__.__subclasses__()",
        ):
            ok, _ = validate_safe_python_ast(bad_code)
            self.assertFalse(ok)

    # ── Phase 2: Physics MVP ───────────────────────────────────────────────────
    def test_physics_kinematics_from_rest(self):
        res = orchestrator.solve(
            "A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find the final velocity.",
            domain="auto",
            interactive=False,
        )
        self.assertEqual(res.domain, "physics")
        self.assertTrue(res.success)
        self.assertTrue(res.verification.verified)
        self.assertEqual(res.verification.details["numeric_value"], 15.0)
        self.assertEqual(res.verification.details["unit"], "m/s")

    def test_physics_unit_conversion_kinetic_energy(self):
        res = orchestrator.solve(
            "Calculate the kinetic energy of a 2 kg ball moving at 36 km/h.",
            domain="physics",
            interactive=False,
        )
        self.assertTrue(res.success)
        # 36 km/h = 10 m/s -> KE = 0.5 * 2 * 10^2 = 100 J
        self.assertAlmostEqual(res.verification.details["numeric_value"], 100.0, places=2)
        self.assertEqual(res.verification.details["unit"], "J")

    def test_physics_multistep_chain(self):
        # F=20 N, m=4 kg -> a=5 m/s^2; from rest for t=3 s -> v=15 m/s
        res = orchestrator.solve(
            "A 4 kg block starts from rest and is pushed by a 20 N force for 3 s. Find the final velocity.",
            domain="physics",
            interactive=False,
        )
        self.assertTrue(res.success)
        self.assertAlmostEqual(res.verification.details["numeric_value"], 15.0, places=2)
        self.assertEqual(len(res.metadata["formulas_used"]), 2)

    def test_physics_waves_and_springs(self):
        wave = orchestrator.solve(
            "A wave has frequency 50 Hz and wavelength 4 m. Find its speed.",
            domain="auto",
            interactive=False,
        )
        self.assertEqual(wave.domain, "physics")
        self.assertTrue(wave.success)
        self.assertAlmostEqual(wave.verification.details["numeric_value"], 200.0, places=2)
        self.assertEqual(wave.verification.details["unit"], "m/s")

    # ── Phase 3: Logic MVP ─────────────────────────────────────────────────────
    def test_logic_modus_ponens_and_syllogism(self):
        mp = orchestrator.solve("P -> Q, P |- Q", domain="auto", interactive=False)
        self.assertEqual(mp.domain, "logic")
        self.assertTrue(mp.success)
        self.assertEqual(mp.final_answer, "Valid Inference")
        self.assertTrue(mp.verification.details["valid"])

        hs = orchestrator.solve("P -> Q, Q -> R |- P -> R", domain="logic", interactive=False)
        self.assertTrue(hs.success)
        self.assertEqual(hs.final_answer, "Valid Inference")

        dem = orchestrator.solve("~(P & Q) |- ~P | ~Q", domain="logic", interactive=False)
        self.assertTrue(dem.success)
        self.assertEqual(dem.final_answer, "Valid Inference")

    def test_logic_fallacy_counterexample_and_classification(self):
        fallacy = orchestrator.solve("P -> Q, Q |- P", domain="logic", interactive=False)
        self.assertTrue(fallacy.success)
        self.assertEqual(fallacy.final_answer, "Invalid Inference")
        self.assertFalse(fallacy.verification.details["valid"])
        self.assertEqual(fallacy.verification.details["counterexample"], {"P": False, "Q": True})

        taut = orchestrator.solve("P | ~P", domain="logic", interactive=False)
        self.assertEqual(taut.final_answer, "Tautology")

        contra = orchestrator.solve("P & ~P", domain="logic", interactive=False)
        self.assertEqual(contra.final_answer, "Contradiction")

    def test_logic_step_validation(self):
        ok = validate_user_proof_step(["P -> Q", "~Q"], "~P")
        self.assertTrue(ok["valid"])
        self.assertEqual(ok["rule"], "Modus Tollens")

        bad = validate_user_proof_step(["P -> Q", "Q"], "P")
        self.assertFalse(bad["valid"])

    def test_logic_predicate_syllogism(self):
        nl = orchestrator.solve(
            "All humans are mortal. Socrates is human. Therefore Socrates is mortal.",
            domain="auto",
            interactive=False,
        )
        self.assertEqual(nl.domain, "logic")
        self.assertTrue(nl.success)
        self.assertTrue(nl.verification.verified)

        formal = orchestrator.solve(
            "forall x (Human(x) -> Mortal(x)), Human(socrates) |- Mortal(socrates)",
            domain="logic",
            interactive=False,
        )
        self.assertTrue(formal.success)
        self.assertTrue(formal.verification.verified)

    # ── Phase 5: Video Scene Bridge + End-to-End Manim Render ──────────────────
    def test_video_bridge_and_manim_render(self):
        prog = orchestrator.solve("Find the second-largest distinct element in an array.", domain="programming", interactive=False)
        title, scenes = domain_result_to_manim_scenes(prog.to_dict())
        self.assertTrue(scenes[0]["phase_label"].startswith("1"))
        self.assertEqual(scenes[1]["phase_label"], "2 • Visual Intuition")
        self.assertEqual(scenes[1]["visual_type"], "array_bars")
        self.assertNotIn("code_callout", scenes[1])
        self.assertNotIn("latex_callout", scenes[1])
        self.assertTrue(any(sc.get("layout") == "split" and "text_callout" in sc for sc in scenes))
        self.assertFalse(any("def second_largest_distinct" in str(sc.get("code_callout", "")) for sc in scenes))
        self.assertTrue(any("Trace Step" in str(sc.get("phase_label", "")) for sc in scenes))
        self.assertTrue(any(sc.get("is_why_moment") for sc in scenes))
        self.assertTrue(scenes[-1]["phase_label"].startswith("4"))

        logic_res = orchestrator.solve("P -> Q, P |- Q", domain="logic", interactive=False)
        _, logic_scenes = domain_result_to_manim_scenes(logic_res.to_dict())
        self.assertEqual(logic_scenes[1]["visual_type"], "logic_gates")
        self.assertTrue(any(sc.get("visual_type") == "truth_table" for sc in logic_scenes))

        self.assertEqual(video.plain_label("Discriminant"), "Number of solutions")
        self.assertEqual(video.plain_label("Coefficient"), "Multiplier")
        blocks = video.UniversalMathAnimation._parse_balance_blocks("x + 3 = 7")
        self.assertIsNotNone(blocks)
        self.assertEqual(len(blocks[0]), 2)
        self.assertEqual(blocks[0][0]["label"], "x")

        # Render a real 4-part beginner video (Question -> Visual Intuition -> Linked Split Step -> Takeaway)
        tmp = tempfile.mkdtemp(prefix="test_axiom_video_")
        try:
            out_mp4 = os.path.join(tmp, "prog_video.mp4")
            four_part = [
                scenes[0],
                scenes[1],
                next(sc for sc in scenes if sc.get("layout") == "split" and "Trace Step" in str(sc.get("phase_label", ""))),
                scenes[-1],
            ]
            video.render_word_problem_manim(four_part, title, out_mp4, quality="low", add_voice=False)
            self.assertTrue(os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ── Phase 4: FastAPI Endpoints Smoke Test ──────────────────────────────────
    def test_fastapi_endpoints(self):
        paths = {getattr(r, "path", None) for r in main.app.routes}
        for expected_path in (
            "/api/axiom/solve",
            "/api/axiom/render-video",
            "/api/programming/solve",
            "/api/physics/solve",
            "/api/logic/solve",
            "/api/logic/validate-step",
            "/api/tutor/respond",
        ):
            self.assertIn(expected_path, paths)

        fake_req = Request({"type": "http", "client": ("127.0.0.1", 12345), "headers": []})

        d1 = main.axiom_multi_solve_api(
            main.MultiDomainSolveRequest(query="P -> Q, P |- Q", domain="auto", interactive=True),
            fake_req,
        )
        self.assertEqual(d1["domain"], "logic")
        sid = d1["metadata"]["tutor_session_id"]

        d2 = main.tutor_respond_api(main.TutorRespondRequest(session_id=sid, answer="Modus Ponens"))
        self.assertTrue(d2["correct"])

        d3 = main.solve_physics_api(
            main.MultiDomainSolveRequest(
                query="An object is dropped from rest and falls for 2 s. Find final velocity.",
                interactive=False,
            ),
            fake_req,
        )
        self.assertAlmostEqual(d3["verification"]["details"]["numeric_value"], 19.62, places=2)

        d4 = main.solve_programming_api(
            main.MultiDomainSolveRequest(
                query="Find the second-largest distinct element in an array.",
                interactive=False,
            ),
            fake_req,
        )
        self.assertTrue(d4["success"])
        self.assertTrue(d4["verification"]["verified"])

        # Verify get_media allows public axiom_*.mp4 at 720p30 while gating private 720p30 files
        def _run_no_await(coro):
            try:
                coro.send(None)
            except StopIteration as stop:
                return stop.value
            finally:
                coro.close()

        pub_dir = os.path.join(main.MEDIA_DIR, "videos", "720p30")
        os.makedirs(pub_dir, exist_ok=True)
        pub_file = os.path.join(pub_dir, "axiom_test_dummy.mp4")
        priv_file = os.path.join(pub_dir, "private_test_dummy.mp4")
        try:
            with open(pub_file, "wb") as f:
                f.write(b"mp4")
            with open(priv_file, "wb") as f:
                f.write(b"mp4")
            resp = _run_no_await(main.get_media("videos/720p30/axiom_test_dummy.mp4", authorization=None))
            self.assertEqual(os.path.abspath(resp.path), os.path.abspath(pub_file))
            with self.assertRaises(HTTPException) as ctx:
                _run_no_await(main.get_media("videos/720p30/private_test_dummy.mp4", authorization=None))
            self.assertEqual(ctx.exception.status_code, 401)
        finally:
            for p in (pub_file, priv_file):
                if os.path.exists(p):
                    os.remove(p)


if __name__ == "__main__":
    unittest.main()
