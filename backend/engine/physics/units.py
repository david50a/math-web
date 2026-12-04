from typing import Dict, Tuple

# Dimensional exponents: (Length L, Mass M, Time T, Current I)
Dim = Tuple[int, int, int, int]

DIM_DIMLESS: Dim = (0, 0, 0, 0)
DIM_LENGTH: Dim = (1, 0, 0, 0)
DIM_MASS: Dim = (0, 1, 0, 0)
DIM_TIME: Dim = (0, 0, 1, 0)
DIM_VELOCITY: Dim = (1, 0, -1, 0)
DIM_ACCEL: Dim = (1, 0, -2, 0)
DIM_FORCE: Dim = (1, 1, -2, 0)
DIM_ENERGY: Dim = (2, 1, -2, 0)
DIM_POWER: Dim = (2, 1, -3, 0)
DIM_MOMENTUM: Dim = (1, 1, -1, 0)
DIM_CURRENT: Dim = (0, 0, 0, 1)
DIM_VOLTAGE: Dim = (2, 1, -3, -1)
DIM_RESISTANCE: Dim = (2, 1, -3, -2)
DIM_FREQ: Dim = (0, 0, -1, 0)
DIM_ANG_VEL: Dim = (0, 0, -1, 0)
DIM_ANG_ACC: Dim = (0, 0, -2, 0)
DIM_SPRING_K: Dim = (0, 1, -2, 0)
DIM_INERTIA: Dim = (2, 1, 0, 0)
DIM_AREA: Dim = (2, 0, 0, 0)
DIM_VOLUME: Dim = (3, 0, 0, 0)
DIM_DENSITY: Dim = (-3, 1, 0, 0)
DIM_PRESSURE: Dim = (-1, 1, -2, 0)
DIM_CHARGE: Dim = (0, 0, 1, 1)

# unit_name -> (scale_to_si, si_unit, dim)
UNIT_TABLE: Dict[str, Tuple[float, str, Dim]] = {
    "m": (1.0, "m", DIM_LENGTH),
    "meter": (1.0, "m", DIM_LENGTH),
    "meters": (1.0, "m", DIM_LENGTH),
    "km": (1000.0, "m", DIM_LENGTH),
    "kilometer": (1000.0, "m", DIM_LENGTH),
    "kilometers": (1000.0, "m", DIM_LENGTH),
    "cm": (0.01, "m", DIM_LENGTH),
    "mm": (0.001, "m", DIM_LENGTH),
    "ft": (0.3048, "m", DIM_LENGTH),
    "mi": (1609.344, "m", DIM_LENGTH),
    "s": (1.0, "s", DIM_TIME),
    "sec": (1.0, "s", DIM_TIME),
    "second": (1.0, "s", DIM_TIME),
    "seconds": (1.0, "s", DIM_TIME),
    "min": (60.0, "s", DIM_TIME),
    "minute": (60.0, "s", DIM_TIME),
    "minutes": (60.0, "s", DIM_TIME),
    "h": (3600.0, "s", DIM_TIME),
    "hr": (3600.0, "s", DIM_TIME),
    "hour": (3600.0, "s", DIM_TIME),
    "hours": (3600.0, "s", DIM_TIME),
    "ms": (0.001, "s", DIM_TIME),
    "m/s": (1.0, "m/s", DIM_VELOCITY),
    "km/h": (1.0 / 3.6, "m/s", DIM_VELOCITY),
    "kph": (1.0 / 3.6, "m/s", DIM_VELOCITY),
    "mph": (0.44704, "m/s", DIM_VELOCITY),
    "m/s^2": (1.0, "m/s^2", DIM_ACCEL),
    "m/s2": (1.0, "m/s^2", DIM_ACCEL),
    "m/s²": (1.0, "m/s^2", DIM_ACCEL),
    "kg": (1.0, "kg", DIM_MASS),
    "g": (0.001, "kg", DIM_MASS),
    "grams": (0.001, "kg", DIM_MASS),
    "n": (1.0, "N", DIM_FORCE),
    "newton": (1.0, "N", DIM_FORCE),
    "newtons": (1.0, "N", DIM_FORCE),
    "kn": (1000.0, "N", DIM_FORCE),
    "j": (1.0, "J", DIM_ENERGY),
    "joule": (1.0, "J", DIM_ENERGY),
    "joules": (1.0, "J", DIM_ENERGY),
    "kj": (1000.0, "J", DIM_ENERGY),
    "w": (1.0, "W", DIM_POWER),
    "watt": (1.0, "W", DIM_POWER),
    "watts": (1.0, "W", DIM_POWER),
    "kw": (1000.0, "W", DIM_POWER),
    "kg*m/s": (1.0, "kg*m/s", DIM_MOMENTUM),
    "a": (1.0, "A", DIM_CURRENT),
    "amp": (1.0, "A", DIM_CURRENT),
    "amps": (1.0, "A", DIM_CURRENT),
    "v": (1.0, "V", DIM_VOLTAGE),
    "volt": (1.0, "V", DIM_VOLTAGE),
    "volts": (1.0, "V", DIM_VOLTAGE),
    "ohm": (1.0, "ohm", DIM_RESISTANCE),
    "ohms": (1.0, "ohm", DIM_RESISTANCE),
    "ω": (1.0, "ohm", DIM_RESISTANCE),
    "hz": (1.0, "Hz", DIM_FREQ),
    "hertz": (1.0, "Hz", DIM_FREQ),
    "khz": (1000.0, "Hz", DIM_FREQ),
    "rad/s": (1.0, "rad/s", DIM_ANG_VEL),
    "rad/s^2": (1.0, "rad/s^2", DIM_ANG_ACC),
    "n/m": (1.0, "N/m", DIM_SPRING_K),
    "n*m": (1.0, "N*m", DIM_ENERGY),
    "kg*m^2": (1.0, "kg*m^2", DIM_INERTIA),
    "m^2": (1.0, "m^2", DIM_AREA),
    "m2": (1.0, "m^2", DIM_AREA),
    "cm^2": (1e-4, "m^2", DIM_AREA),
    "m^3": (1.0, "m^3", DIM_VOLUME),
    "m3": (1.0, "m^3", DIM_VOLUME),
    "l": (0.001, "m^3", DIM_VOLUME),
    "liter": (0.001, "m^3", DIM_VOLUME),
    "liters": (0.001, "m^3", DIM_VOLUME),
    "ml": (1e-6, "m^3", DIM_VOLUME),
    "kg/m^3": (1.0, "kg/m^3", DIM_DENSITY),
    "g/cm^3": (1000.0, "kg/m^3", DIM_DENSITY),
    "pa": (1.0, "Pa", DIM_PRESSURE),
    "pascal": (1.0, "Pa", DIM_PRESSURE),
    "pascals": (1.0, "Pa", DIM_PRESSURE),
    "kpa": (1000.0, "Pa", DIM_PRESSURE),
    "atm": (101325.0, "Pa", DIM_PRESSURE),
    "c": (1.0, "C", DIM_CHARGE),
    "coulomb": (1.0, "C", DIM_CHARGE),
    "coulombs": (1.0, "C", DIM_CHARGE),
}

VAR_DIMENSIONS: Dict[str, Tuple[Dim, str, str]] = {
    "v": (DIM_VELOCITY, "m/s", "final velocity"),
    "v0": (DIM_VELOCITY, "m/s", "initial velocity"),
    "a": (DIM_ACCEL, "m/s^2", "acceleration"),
    "t": (DIM_TIME, "s", "time"),
    "x": (DIM_LENGTH, "m", "displacement / distance"),
    "h": (DIM_LENGTH, "m", "height"),
    "r": (DIM_LENGTH, "m", "radius"),
    "m": (DIM_MASS, "kg", "mass"),
    "F": (DIM_FORCE, "N", "net force"),
    "KE": (DIM_ENERGY, "J", "kinetic energy"),
    "PE": (DIM_ENERGY, "J", "potential energy"),
    "W": (DIM_ENERGY, "J", "work"),
    "P": (DIM_POWER, "W", "power"),
    "p": (DIM_MOMENTUM, "kg*m/s", "momentum"),
    "V": (DIM_VOLTAGE, "V", "voltage"),
    "I": (DIM_CURRENT, "A", "current"),
    "R": (DIM_RESISTANCE, "ohm", "resistance"),
    "g": (DIM_ACCEL, "m/s^2", "gravitational acceleration"),
    "k": (DIM_SPRING_K, "N/m", "spring constant"),
    "freq": (DIM_FREQ, "Hz", "frequency"),
    "lam": (DIM_LENGTH, "m", "wavelength"),
    "omega": (DIM_ANG_VEL, "rad/s", "angular velocity"),
    "omega0": (DIM_ANG_VEL, "rad/s", "initial angular velocity"),
    "alpha": (DIM_ANG_ACC, "rad/s^2", "angular acceleration"),
    "Irot": (DIM_INERTIA, "kg*m^2", "moment of inertia"),
    "tau": (DIM_ENERGY, "N*m", "torque"),
    "area": (DIM_AREA, "m^2", "area"),
    "V_vol": (DIM_VOLUME, "m^3", "volume"),
    "rho": (DIM_DENSITY, "kg/m^3", "density"),
    "P_pres": (DIM_PRESSURE, "Pa", "pressure"),
    "T_per": (DIM_TIME, "s", "period"),
    "q_chg": (DIM_CHARGE, "C", "electric charge"),
    "J_imp": (DIM_MOMENTUM, "N*s", "impulse"),
}


def convert_to_si(value: float, unit_str: str) -> Tuple[float, str, Dim]:
    key = (unit_str or "").strip().lower()
    if key in UNIT_TABLE:
        scale, si_unit, dim = UNIT_TABLE[key]
        return value * scale, si_unit, dim
    return value, unit_str, DIM_DIMLESS


def dim_add(d1: Dim, d2: Dim) -> Dim:
    return (d1[0] + d2[0], d1[1] + d2[1], d1[2] + d2[2], d1[3] + d2[3])


def dim_sub(d1: Dim, d2: Dim) -> Dim:
    return (d1[0] - d2[0], d1[1] - d2[1], d1[2] - d2[2], d1[3] - d2[3])


def dim_scale(d: Dim, k: int) -> Dim:
    return (d[0] * k, d[1] * k, d[2] * k, d[3] * k)


def format_dim(d: Dim) -> str:
    names = ("L", "M", "T", "I")
    parts = [f"{n}^{p}" if p != 1 else n for n, p in zip(names, d) if p != 0]
    return " · ".join(parts) if parts else "1 (dimensionless)"
