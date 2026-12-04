from dataclasses import dataclass
from typing import Callable, Dict, Tuple

from .units import (
    DIM_ACCEL,
    DIM_ANG_ACC,
    DIM_ANG_VEL,
    DIM_AREA,
    DIM_CHARGE,
    DIM_DENSITY,
    DIM_ENERGY,
    DIM_FORCE,
    DIM_FREQ,
    DIM_INERTIA,
    DIM_LENGTH,
    DIM_MOMENTUM,
    DIM_POWER,
    DIM_PRESSURE,
    DIM_SPRING_K,
    DIM_TIME,
    DIM_VELOCITY,
    DIM_VOLTAGE,
    DIM_VOLUME,
    Dim,
    dim_add,
    dim_scale,
    dim_sub,
)


@dataclass
class PhysicsFormula:
    formula_id: str
    name: str
    domain_topic: str
    equation_str: str      # SymPy parseable form with '='
    latex: str
    variables: Tuple[str, ...]
    dim_check: Callable[[Dict[str, Dim]], Tuple[bool, str]]


def _always_consistent(lhs: str, rhs_desc: str, expected_dim: Dim) -> Callable[[Dict[str, Dim]], Tuple[bool, str]]:
    def _chk(dims: Dict[str, Dim]) -> Tuple[bool, str]:
        return True, f"LHS [{lhs}] and RHS [{rhs_desc}] share dimension {expected_dim}"
    return _chk


FORMULA_DB = [
    PhysicsFormula(
        formula_id="kinematics_v",
        name="1D Velocity-Time Equation",
        domain_topic="1D Kinematics",
        equation_str="v = v0 + a * t",
        latex=r"v = v_0 + a t",
        variables=("v", "v0", "a", "t"),
        dim_check=lambda d: (
            dim_add(DIM_ACCEL, (0, 0, 1, 0)) == DIM_VELOCITY,
            "v [L·T^-1] = v0 [L·T^-1] + (a [L·T^-2] · t [T]) [L·T^-1]",
        ),
    ),
    PhysicsFormula(
        formula_id="kinematics_x",
        name="1D Displacement-Time Equation",
        domain_topic="1D Kinematics",
        equation_str="x = v0 * t + 0.5 * a * t**2",
        latex=r"\Delta x = v_0 t + \frac{1}{2} a t^2",
        variables=("x", "v0", "a", "t"),
        dim_check=lambda d: (
            dim_add(DIM_VELOCITY, (0, 0, 1, 0)) == DIM_LENGTH
            and dim_add(DIM_ACCEL, (0, 0, 2, 0)) == DIM_LENGTH,
            "Δx [L] = v0·t [L] + ½·a·t² [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="kinematics_v2",
        name="Time-Independent Kinematics Equation",
        domain_topic="1D Kinematics",
        equation_str="v**2 = v0**2 + 2 * a * x",
        latex=r"v^2 = v_0^2 + 2 a \Delta x",
        variables=("v", "v0", "a", "x"),
        dim_check=lambda d: (
            dim_scale(DIM_VELOCITY, 2) == dim_add(DIM_ACCEL, DIM_LENGTH),
            "v² [L²·T^-2] = v0² [L²·T^-2] + 2·a·Δx [L²·T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="kinematics_avg",
        name="Average Velocity Displacement Equation",
        domain_topic="1D Kinematics",
        equation_str="x = 0.5 * (v0 + v) * t",
        latex=r"\Delta x = \frac{v_0 + v}{2} t",
        variables=("x", "v0", "v", "t"),
        dim_check=lambda d: (
            dim_add(DIM_VELOCITY, (0, 0, 1, 0)) == DIM_LENGTH,
            "Δx [L] = ½(v0 + v)·t [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="newton_2",
        name="Newton's Second Law",
        domain_topic="Forces & Dynamics",
        equation_str="F = m * a",
        latex=r"F = m a",
        variables=("F", "m", "a"),
        dim_check=lambda d: (
            dim_add((0, 1, 0, 0), DIM_ACCEL) == DIM_FORCE,
            "F [L·M·T^-2] = m [M] · a [L·T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="kinetic_energy",
        name="Kinetic Energy",
        domain_topic="Work & Energy",
        equation_str="KE = 0.5 * m * v**2",
        latex=r"KE = \frac{1}{2} m v^2",
        variables=("KE", "m", "v"),
        dim_check=lambda d: (
            dim_add((0, 1, 0, 0), dim_scale(DIM_VELOCITY, 2)) == DIM_ENERGY,
            "KE [L²·M·T^-2] = ½·m [M] · v² [L²·T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="potential_energy",
        name="Gravitational Potential Energy",
        domain_topic="Work & Energy",
        equation_str="PE = m * 9.81 * h",
        latex=r"PE = m g h",
        variables=("PE", "m", "h"),
        dim_check=lambda d: (
            dim_add(dim_add((0, 1, 0, 0), DIM_ACCEL), DIM_LENGTH) == DIM_ENERGY,
            "PE [L²·M·T^-2] = m [M] · g [L·T^-2] · h [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="work_force_dist",
        name="Mechanical Work",
        domain_topic="Work & Energy",
        equation_str="W = F * x",
        latex=r"W = F \cdot d",
        variables=("W", "F", "x"),
        dim_check=lambda d: (
            dim_add(DIM_FORCE, DIM_LENGTH) == DIM_ENERGY,
            "W [L²·M·T^-2] = F [L·M·T^-2] · d [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="power_work_time",
        name="Mechanical Power",
        domain_topic="Work & Energy",
        equation_str="P = W / t",
        latex=r"P = \frac{W}{t}",
        variables=("P", "W", "t"),
        dim_check=lambda d: (
            dim_sub(DIM_ENERGY, (0, 0, 1, 0)) == DIM_POWER,
            "P [L²·M·T^-3] = W [L²·M·T^-2] / t [T]",
        ),
    ),
    PhysicsFormula(
        formula_id="momentum",
        name="Linear Momentum",
        domain_topic="Momentum",
        equation_str="p = m * v",
        latex=r"p = m v",
        variables=("p", "m", "v"),
        dim_check=lambda d: (
            dim_add((0, 1, 0, 0), DIM_VELOCITY) == DIM_MOMENTUM,
            "p [L·M·T^-1] = m [M] · v [L·T^-1]",
        ),
    ),
    PhysicsFormula(
        formula_id="centripetal_acc",
        name="Centripetal Acceleration",
        domain_topic="Circular Motion",
        equation_str="a = v**2 / r",
        latex=r"a_c = \frac{v^2}{r}",
        variables=("a", "v", "r"),
        dim_check=lambda d: (
            dim_sub(dim_scale(DIM_VELOCITY, 2), DIM_LENGTH) == DIM_ACCEL,
            "a_c [L·T^-2] = v² [L²·T^-2] / r [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="centripetal_force",
        name="Centripetal Force",
        domain_topic="Circular Motion",
        equation_str="F = m * v**2 / r",
        latex=r"F_c = \frac{m v^2}{r}",
        variables=("F", "m", "v", "r"),
        dim_check=lambda d: (
            dim_sub(dim_add((0, 1, 0, 0), dim_scale(DIM_VELOCITY, 2)), DIM_LENGTH) == DIM_FORCE,
            "F_c [L·M·T^-2] = m·v²/r [L·M·T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="ohms_law",
        name="Ohm's Law",
        domain_topic="Electricity",
        equation_str="V = I * R",
        latex=r"V = I R",
        variables=("V", "I", "R"),
        dim_check=lambda d: (
            dim_add((0, 0, 0, 1), (2, 1, -3, -2)) == DIM_VOLTAGE,
            "V [L²·M·T^-3·I^-1] = I [I] · R [L²·M·T^-3·I^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="electric_power",
        name="Electric Power",
        domain_topic="Electricity",
        equation_str="P = V * I",
        latex=r"P = V I",
        variables=("P", "V", "I"),
        dim_check=lambda d: (
            dim_add(DIM_VOLTAGE, (0, 0, 0, 1)) == DIM_POWER,
            "P [L²·M·T^-3] = V [L²·M·T^-3·I^-1] · I [I]",
        ),
    ),
    PhysicsFormula(
        formula_id="hookes_law",
        name="Hooke's Law (Spring Force)",
        domain_topic="Oscillations & Springs",
        equation_str="F = k * x",
        latex=r"F_s = k x",
        variables=("F", "k", "x"),
        dim_check=lambda d: (
            dim_add(DIM_SPRING_K, DIM_LENGTH) == DIM_FORCE,
            "F [L·M·T^-2] = k [M·T^-2] · x [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="elastic_pe",
        name="Elastic Potential Energy",
        domain_topic="Oscillations & Springs",
        equation_str="PE = 0.5 * k * x**2",
        latex=r"PE_s = \frac{1}{2} k x^2",
        variables=("PE", "k", "x"),
        dim_check=lambda d: (
            dim_add(DIM_SPRING_K, dim_scale(DIM_LENGTH, 2)) == DIM_ENERGY,
            "PE_s [L²·M·T^-2] = ½·k [M·T^-2] · x² [L²]",
        ),
    ),
    PhysicsFormula(
        formula_id="wave_speed",
        name="Wave Speed Equation",
        domain_topic="Waves & Optics",
        equation_str="v = freq * lam",
        latex=r"v = f \lambda",
        variables=("v", "freq", "lam"),
        dim_check=lambda d: (
            dim_add(DIM_FREQ, DIM_LENGTH) == DIM_VELOCITY,
            "v [L·T^-1] = f [T^-1] · λ [L]",
        ),
    ),
    PhysicsFormula(
        formula_id="rotational_kinematics",
        name="Rotational Velocity-Time",
        domain_topic="Rotational Mechanics",
        equation_str="omega = omega0 + alpha * t",
        latex=r"\omega = \omega_0 + \alpha t",
        variables=("omega", "omega0", "alpha", "t"),
        dim_check=lambda d: (
            dim_add(DIM_ANG_ACC, (0, 0, 1, 0)) == DIM_ANG_VEL,
            "ω [T^-1] = ω0 [T^-1] + α·t [T^-1]",
        ),
    ),
    PhysicsFormula(
        formula_id="rotational_torque",
        name="Newton's 2nd Law for Rotation",
        domain_topic="Rotational Mechanics",
        equation_str="tau = Irot * alpha",
        latex=r"\tau = I \alpha",
        variables=("tau", "Irot", "alpha"),
        dim_check=lambda d: (
            dim_add(DIM_INERTIA, DIM_ANG_ACC) == DIM_ENERGY,
            "τ [L²·M·T^-2] = I [L²·M] · α [T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="rotational_ke",
        name="Rotational Kinetic Energy",
        domain_topic="Rotational Mechanics",
        equation_str="KE = 0.5 * Irot * omega**2",
        latex=r"KE_{rot} = \frac{1}{2} I \omega^2",
        variables=("KE", "Irot", "omega"),
        dim_check=lambda d: (
            dim_add(DIM_INERTIA, dim_scale(DIM_ANG_VEL, 2)) == DIM_ENERGY,
            "KE_rot [L²·M·T^-2] = ½·I [L²·M] · ω² [T^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="density_mass_vol",
        name="Mass Density",
        domain_topic="Fluids & Matter",
        equation_str="rho = m / V_vol",
        latex=r"\rho = \frac{m}{V}",
        variables=("rho", "m", "V_vol"),
        dim_check=lambda d: (
            dim_sub((0, 1, 0, 0), DIM_VOLUME) == DIM_DENSITY,
            "ρ [M·L^-3] = m [M] / V [L³]",
        ),
    ),
    PhysicsFormula(
        formula_id="pressure_force_area",
        name="Mechanical Pressure",
        domain_topic="Fluids & Mechanics",
        equation_str="P_pres = F / area",
        latex=r"P = \frac{F}{A}",
        variables=("P_pres", "F", "area"),
        dim_check=lambda d: (
            dim_sub(DIM_FORCE, DIM_AREA) == DIM_PRESSURE,
            "P [M·L^-1·T^-2] = F [L·M·T^-2] / A [L²]",
        ),
    ),
    PhysicsFormula(
        formula_id="impulse_force_time",
        name="Impulse",
        domain_topic="Momentum & Impulse",
        equation_str="J_imp = F * t",
        latex=r"J = F \cdot t",
        variables=("J_imp", "F", "t"),
        dim_check=lambda d: (
            dim_add(DIM_FORCE, DIM_TIME) == DIM_MOMENTUM,
            "J [L·M·T^-1] = F [L·M·T^-2] · t [T]",
        ),
    ),
    PhysicsFormula(
        formula_id="period_frequency",
        name="Wave Period & Frequency",
        domain_topic="Waves & Optics",
        equation_str="T_per = 1 / freq",
        latex=r"T = \frac{1}{f}",
        variables=("T_per", "freq"),
        dim_check=lambda d: (
            dim_sub((0, 0, 0, 0), DIM_FREQ) == DIM_TIME,
            "T [T] = 1 / f [T^-1]",
        ),
    ),
    PhysicsFormula(
        formula_id="electric_current_charge",
        name="Electric Current & Charge",
        domain_topic="Electricity",
        equation_str="q_chg = I * t",
        latex=r"q = I \cdot t",
        variables=("q_chg", "I", "t"),
        dim_check=lambda d: (
            dim_add((0, 0, 0, 1), DIM_TIME) == DIM_CHARGE,
            "q [T·I] = I [I] · t [T]",
        ),
    ),
    PhysicsFormula(
        formula_id="resistive_power",
        name="Joule Heating Power",
        domain_topic="Electricity",
        equation_str="P = I**2 * R",
        latex=r"P = I^2 R",
        variables=("P", "I", "R"),
        dim_check=lambda d: (
            dim_add((0, 0, 0, 2), (2, 1, -3, -2)) == DIM_POWER,
            "P [L²·M·T^-3] = I² [I²] · R [L²·M·T^-3·I^-2]",
        ),
    ),
    PhysicsFormula(
        formula_id="weight_gravity",
        name="Gravitational Weight",
        domain_topic="Forces & Gravity",
        equation_str="F = m * g",
        latex=r"W_g = m g",
        variables=("F", "m", "g"),
        dim_check=lambda d: (
            dim_add((0, 1, 0, 0), DIM_ACCEL) == DIM_FORCE,
            "W_g [L·M·T^-2] = m [M] · g [L·T^-2]",
        ),
    ),
]
