import unittest
from engine.vector_engine import solve_vector_operation, parse_linear_combination_expr, get_vector_presets
from fastapi.testclient import TestClient
from main import app

class TestVectorEngine(unittest.TestCase):
    def test_parse_linear_combination_expr(self):
        c1, c2, target = parse_linear_combination_expr("w = 2u - v")
        self.assertEqual(c1, 2.0)
        self.assertEqual(c2, -1.0)
        self.assertEqual(target, "w")

        c1, c2, target = parse_linear_combination_expr("r = 3u + 2.5v")
        self.assertEqual(c1, 3.0)
        self.assertEqual(c2, 2.5)
        self.assertEqual(target, "r")

        c1, c2, target = parse_linear_combination_expr("2u - v")
        self.assertEqual(c1, 2.0)
        self.assertEqual(c2, -1.0)

        c1, c2, target = parse_linear_combination_expr("-u + 4v")
        self.assertEqual(c1, -1.0)
        self.assertEqual(c2, 4.0)

    def test_solve_linear_combination_2d(self):
        # u = [3, 1], v = [1, 4], w = 2u - v = 2*[3, 1] - [1, 4] = [6, 2] - [1, 4] = [5, -2]
        res = solve_vector_operation(
            op="linear_combination",
            u_str="[3, 1]",
            v_str="[1, 4]",
            expression="w = 2u - v"
        )
        self.assertEqual(res["operation"], "linear_combination")
        self.assertEqual(res["result"], [5.0, -2.0])
        self.assertEqual(res["scalar_c"], 2.0)
        self.assertEqual(res["scalar_d"], -1.0)
        self.assertEqual(res["scaled_u"], [6.0, 2.0])
        self.assertEqual(res["scaled_v"], [-1.0, -4.0])
        self.assertTrue(res["is_linearly_independent"])
        self.assertIn("5.00", res["final_answer"])
        self.assertIn("-2.00", res["final_answer"])
        self.assertGreaterEqual(len(res["steps"]), 3)

    def test_solve_linear_combination_3d(self):
        # u = [1, 2, 3], v = [0, -1, 2], w = 2u - v = [2, 4, 6] - [0, -1, 2] = [2, 5, 4]
        res = solve_vector_operation(
            op="linear_combination",
            u_str="[1, 2, 3]",
            v_str="[0, -1, 2]",
            expression="w = 2u - v"
        )
        self.assertEqual(res["dimension"], 3)
        self.assertEqual(res["result"], [2.0, 5.0, 4.0])
        self.assertIn("2.00", res["final_answer"])
        self.assertIn("5.00", res["final_answer"])
        self.assertIn("4.00", res["final_answer"])

    def test_solve_linear_combination_collinear(self):
        # u = [2, 4], v = [4, 8] -> Collinear
        res = solve_vector_operation(
            op="linear_combination",
            u_str="[2, 4]",
            v_str="[4, 8]",
            scalar_c=2.0,
            scalar_d=-1.0
        )
        self.assertFalse(res["is_linearly_independent"])
        self.assertEqual(res["result"], [0.0, 0.0])

    def test_presets_include_linear_combination(self):
        presets = get_vector_presets()
        lin_preset = next((p for p in presets if p["id"] == "linear_combination_2u_minus_v"), None)
        self.assertIsNotNone(lin_preset)
        self.assertEqual(lin_preset["op"], "linear_combination")
        self.assertEqual(lin_preset["expression"], "w = 2u - v")

    def test_api_endpoint_vector_solve(self):
        client = TestClient(app)
        payload = {
            "operation": "linear_combination",
            "u": "[3, 1]",
            "v": "[1, 4]",
            "expression": "w = 2u - v"
        }
        response = client.post("/api/vector/solve", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["result"], [5.0, -2.0])
        self.assertEqual(data["expression"], "w = 2u - v")

if __name__ == "__main__":
    unittest.main()
