import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'engine'))

from engine import algebra

print("Testing multi-variable equation solver...")

# Test 1: 2-variable linear system via solve_equation
print("\n--- Test 1: 2x + 3y = 8, x - y = -1 (solve_equation with many_variables) ---")
sol1, steps1 = algebra.solve_equation("2x + 3y = 8, x - y = -1", type_of_equation="many_variables")
print("Solution:", sol1)
print(f"Total steps: {len(steps1)}")
for s in steps1[:4]:
    print(f"  {s.description}: {s.latex}")

# Test 2: Auto detection in solve_equation
print("\n--- Test 2: Auto detection in solve_equation ---")
sol2, steps2 = algebra.solve_equation(["2x + 3y = 8", "x - y = -1"])
print("Solution:", sol2)

# Test 3: Elimination method
print("\n--- Test 3: Elimination method ---")
sol3, steps3, fl3 = algebra.solve_2x2_system("2x + 3y = 8", "x - y = -1", method="elimination")
print("Elimination Final:", fl3)

# Test 4: Matrix / Cramer's rule method
print("\n--- Test 4: Matrix / Cramer's rule method ---")
sol4, steps4, fl4 = algebra.solve_2x2_system("2x + 3y = 8", "x - y = -1", method="matrix")
print("Matrix Final:", fl4)

# Test 5: 3-variable system
print("\n--- Test 5: 3-variable system x + y + z = 6, 2x - y + z = 3, x - y - z = 0 ---")
sol5, steps5 = algebra.solve_equation("x + y + z = 6, 2x - y + z = 3, x - y - z = 0")
print("3-Var Solution:", sol5)

# Test 6: Inconsistent system
print("\n--- Test 6: Inconsistent system x + y = 2, x + y = 5 ---")
sol6, steps6 = algebra.solve_equation("x + y = 2, x + y = 5")
print("Inconsistent Solution:", sol6)

# Test 7: Dependent system
print("\n--- Test 7: Dependent system x + y = 2, 2x + 2y = 4 ---")
sol7, steps7 = algebra.solve_equation("x + y = 2, 2x + 2y = 4")
print("Dependent Solution:", sol7)

# Test 8: Single equation with 2 variables (Literal equation)
print("\n--- Test 8: Single equation with 2 variables 2x + 3y = 6 ---")
sol8, steps8 = algebra.solve_equation("2x + 3y = 6", target_var="y")
print("Literal Equation Solution:", sol8)

# Test 9: Non-linear system (circle and line)
print("\n--- Test 9: Non-linear system x^2 + y^2 = 25, y = x + 1 ---")
sol9, steps9 = algebra.solve_equation("x^2 + y^2 = 25, y = x + 1")
print("Non-linear Solution:", sol9)

# Test 10: Backward compatibility with single variable equation
print("\n--- Test 10: Single-variable equation x^2 - 5x + 6 = 0 ---")
*sol10, steps10 = algebra.solve_equation("x^2 - 5x + 6 = 0", type_of_equation="one_variable")
print("Single-var Quadratic roots:", sol10)


# Test 11: solve_algebra_pure with multi-variable system
print("\n--- Test 11: solve_algebra_pure with system ---")
ans11, steps11 = algebra.solve_algebra_pure("2x + 3y = 8; x - y = -1")
print("solve_algebra_pure result:", ans11)

print("\nALL MULTI-VARIABLE ENGINE TESTS COMPLETED!")
