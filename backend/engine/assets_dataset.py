"""
QED Solve — Visual Illustration & Icon Dataset Engine
=====================================================

Provides a curated, extensible on-disk dataset of crisp vector SVG illustrations
(`backend/assets/illustrations/*.svg` + `manifest.json`) shared across:
  1. Video Engines (Manim CE via SVGMobject, Remotion, Word Problem Canvas Player)
  2. Core Solving Engines (Math, Physics, Logic, Programming, Word Problems)

Users can also drop custom `.svg` or `.png` files into `backend/assets/illustrations/`
and they will be auto-discovered alongside the built-in 30-asset catalog.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_THIS_DIR)
ASSETS_DIR = os.path.join(_BACKEND_DIR, "assets", "illustrations")
MANIFEST_PATH = os.path.join(ASSETS_DIR, "manifest.json")


@dataclass
class IllustrationAsset:
    id: str
    name: str
    category: str
    domains: List[str]
    keywords: List[str]
    prop_types: List[str]
    file: str
    accent_color: str = "#38BDF8"
    file_path: str = ""
    svg_url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "domains": self.domains,
            "keywords": self.keywords,
            "prop_types": self.prop_types,
            "file": self.file,
            "accent_color": self.accent_color,
            "svg_url": self.svg_url,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Built-in 30-Asset Vector SVG Dataset (Manim SVGMobject + Browser compatible)
# Pure geometric primitives (no CSS filters/gradients) for 100% Manim fidelity.
# ─────────────────────────────────────────────────────────────────────────────

_BUILTIN_MANIFEST: List[Dict[str, Any]] = [
    # Logic & Puzzles
    {"id": "apple", "name": "Red Apple", "category": "logic", "domains": ["logic", "math", "word_problem"], "keywords": ["apple", "apples", "fruit", "orchard"], "prop_types": ["apple"], "file": "apple.svg", "accent_color": "#EF4444"},
    {"id": "orange", "name": "Orange Fruit", "category": "logic", "domains": ["logic", "math", "word_problem"], "keywords": ["orange", "oranges", "citrus", "fruit"], "prop_types": ["orange"], "file": "orange.svg", "accent_color": "#F97316"},
    {"id": "fruit_mix", "name": "Apples & Oranges Mix", "category": "logic", "domains": ["logic", "word_problem"], "keywords": ["apples and oranges", "mixed fruit", "both fruits"], "prop_types": ["fruit_mix"], "file": "fruit_mix.svg", "accent_color": "#F59E0B"},
    {"id": "crate_box", "name": "Labeled Crate Box", "category": "logic", "domains": ["logic", "math", "word_problem"], "keywords": ["box", "boxes", "crate", "container", "jar", "mislabeled", "open-topped"], "prop_types": ["box", "box_mislabeled"], "file": "crate_box.svg", "accent_color": "#D97706"},
    {"id": "knight", "name": "Logic Shield & Knight", "category": "logic", "domains": ["logic"], "keywords": ["knight", "knave", "truth", "liar", "premise", "syllogism", "deduce", "proof"], "prop_types": ["knight"], "file": "knight.svg", "accent_color": "#60A5FA"},
    {"id": "lightbulb", "name": "Insight Lightbulb", "category": "logic", "domains": ["logic", "math", "physics", "programming"], "keywords": ["idea", "insight", "puzzle", "tautology", "logic", "deduction", "key insight"], "prop_types": ["lightbulb"], "file": "lightbulb.svg", "accent_color": "#FACC15"},
    # Motion & Vehicles
    {"id": "car", "name": "Sports Car", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["car", "vehicle", "auto", "truck", "bus", "drive", "drives", "driving", "highway", "mph", "km/h"], "prop_types": ["car"], "file": "car.svg", "accent_color": "#38BDF8"},
    {"id": "train", "name": "Express Train", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["train", "trains", "locomotive", "station", "railway", "track", "catch up"], "prop_types": ["train"], "file": "train.svg", "accent_color": "#F59E0B"},
    {"id": "rocket", "name": "Space Rocket", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["rocket", "launch", "spaceship", "thrust", "orbit", "space"], "prop_types": ["rocket"], "file": "rocket.svg", "accent_color": "#EC4899"},
    {"id": "bicycle", "name": "Cyclist Bicycle", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["cyclist", "bike", "bicycle", "rides", "riding", "pedaling"], "prop_types": ["bicycle"], "file": "bicycle.svg", "accent_color": "#22C55E"},
    # Physics & Mechanics
    {"id": "ball", "name": "Projectile Ball", "category": "physics", "domains": ["physics", "math", "word_problem"], "keywords": ["ball", "thrown", "dropped", "free fall", "projectile", "stone", "cliff", "gravity", "height"], "prop_types": ["ball"], "file": "ball.svg", "accent_color": "#F97316"},
    {"id": "force_block", "name": "Mass & Force Block", "category": "physics", "domains": ["physics"], "keywords": ["force", "mass", "newton", "block", "friction", "acceleration", "momentum", "kinetic", "work", "energy"], "prop_types": ["block_force"], "file": "force_block.svg", "accent_color": "#6366F1"},
    {"id": "spring", "name": "Hooke's Law Spring", "category": "physics", "domains": ["physics"], "keywords": ["spring", "hooke", "elastic", "oscillation", "stiffness", "coil"], "prop_types": ["spring"], "file": "spring.svg", "accent_color": "#A855F7"},
    {"id": "pendulum", "name": "Simple Pendulum", "category": "physics", "domains": ["physics"], "keywords": ["pendulum", "swing", "period", "harmonic", "bob"], "prop_types": ["pendulum"], "file": "pendulum.svg", "accent_color": "#14B8A6"},
    {"id": "circuit", "name": "Electric Circuit", "category": "physics", "domains": ["physics"], "keywords": ["circuit", "voltage", "current", "resistance", "ohm", "battery", "resistor", "volt", "amp"], "prop_types": ["battery", "resistor", "circuit"], "file": "circuit.svg", "accent_color": "#EAB308"},
    {"id": "wave", "name": "Sinusoidal Wave", "category": "physics", "domains": ["physics", "math"], "keywords": ["wave", "wavelength", "frequency", "hz", "sin", "cos", "trigonometry", "amplitude", "sound", "light"], "prop_types": ["wave"], "file": "wave.svg", "accent_color": "#06B6D4"},
    {"id": "magnet", "name": "Horseshoe Magnet", "category": "physics", "domains": ["physics"], "keywords": ["magnet", "magnetic", "field", "flux", "charge", "electromagnetic", "lorentz"], "prop_types": ["magnet"], "file": "magnet.svg", "accent_color": "#EF4444"},
    # Geometry & Math
    {"id": "right_triangle", "name": "Right Triangle", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["right triangle", "hypotenuse", "pythagorean", "pythagoras", "leg", "ladder", "wall", "elevation"], "prop_types": ["right_triangle", "ladder_wall"], "file": "right_triangle.svg", "accent_color": "#38BDF8"},
    {"id": "rectangle_plot", "name": "Rectangular Plot", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["rectangle", "rectangular", "garden", "perimeter", "length and width", "field", "fence"], "prop_types": ["rectangle_plot"], "file": "rectangle_plot.svg", "accent_color": "#10B981"},
    {"id": "cylinder_3d", "name": "3D Cylinder Solid", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["cylinder", "volume", "surface area", "radius", "sphere", "cone", "3d"], "prop_types": ["cylinder_3d"], "file": "cylinder_3d.svg", "accent_color": "#8B5CF6"},
    {"id": "parabola_graph", "name": "Parabola & Vertex Graph", "category": "math", "domains": ["math", "word_problem"], "keywords": ["quadratic", "parabola", "vertex", "derivative", "integral", "calculus", "extremum", "minimum", "maximum", "optimize", "function"], "prop_types": ["parabola_graph"], "file": "parabola_graph.svg", "accent_color": "#3B82F6"},
    {"id": "matrix_grid", "name": "Linear Algebra Matrix", "category": "math", "domains": ["math"], "keywords": ["matrix", "matrices", "determinant", "det(", "eigen", "rref", "inverse", "cramer", "linear algebra", "multiply"], "prop_types": ["matrix_grid"], "file": "matrix_grid.svg", "accent_color": "#D946EF"},
    {"id": "balance_scale", "name": "Algebraic Balance Scale", "category": "math", "domains": ["math", "word_problem"], "keywords": ["equation", "solve", "linear", "balance", "system", "sum of", "consecutive", "algebra", "unknown"], "prop_types": ["balance_scale"], "file": "balance_scale.svg", "accent_color": "#F59E0B"},
    # Word Problems & Everyday
    {"id": "water_tank", "name": "Work Rate Tank & Pipes", "category": "word_problem", "domains": ["math", "word_problem"], "keywords": ["tank", "pipe", "pipes", "worker", "workers", "work together", "fill", "pool", "tap", "pump"], "prop_types": ["tank"], "file": "water_tank.svg", "accent_color": "#0EA5E9"},
    {"id": "beaker", "name": "Chemistry Mixture Beaker", "category": "word_problem", "domains": ["math", "word_problem", "physics"], "keywords": ["mixture", "solution", "concentration", "acid", "salt", "chem", "beaker", "liter", "liters", "alloy"], "prop_types": ["beaker"], "file": "beaker.svg", "accent_color": "#10B981"},
    {"id": "coin", "name": "Gold Coin & Finance", "category": "word_problem", "domains": ["math", "word_problem"], "keywords": ["dollar", "dollars", "cost", "price", "discount", "interest", "invest", "ticket", "tickets", "money", "profit", "coin", "$"], "prop_types": ["coin", "price_tag"], "file": "coin.svg", "accent_color": "#FACC15"},
    {"id": "clock", "name": "Time & Age Clock", "category": "word_problem", "domains": ["math", "word_problem", "physics"], "keywords": ["age", "older", "younger", "years", "hours", "minutes", "time", "clock", "schedule"], "prop_types": ["clock"], "file": "clock.svg", "accent_color": "#38BDF8"},
    # Coding & Algorithms
    {"id": "array_cells", "name": "Array Data Structure", "category": "coding", "domains": ["programming", "computer_science"], "keywords": ["array", "list", "sorted", "binary search", "subarray", "sliding window", "pointer", "index", "merge", "quick"], "prop_types": ["array_cells"], "file": "array_cells.svg", "accent_color": "#38BDF8"},
    {"id": "hash_map", "name": "Hash Map Buckets", "category": "coding", "domains": ["programming", "computer_science"], "keywords": ["hash", "map", "dict", "two sum", "frequency", "anagram", "duplicate", "lookup", "table"], "prop_types": ["hash_map"], "file": "hash_map.svg", "accent_color": "#A855F7"},
    {"id": "stack_frames", "name": "Call Stack & Brackets", "category": "coding", "domains": ["programming", "computer_science"], "keywords": ["stack", "parentheses", "brackets", "recursion", "fibonacci", "dfs", "lifo", "push", "pop"], "prop_types": ["stack", "tree_node"], "file": "stack_frames.svg", "accent_color": "#10B981"},
    {"id": "binary_tree", "name": "Binary Tree", "category": "coding", "domains": ["programming", "computer_science"], "keywords": ["tree", "binary tree", "bst", "heap", "root", "leaf", "traversal", "inorder", "preorder"], "prop_types": ["binary_tree"], "file": "binary_tree.svg", "accent_color": "#22C55E"},
    {"id": "graph_network", "name": "Graph & Shortest Path", "category": "coding", "domains": ["programming", "computer_science", "math"], "keywords": ["graph", "vertex", "vertices", "edge", "edges", "bfs", "dijkstra", "shortest path", "network"], "prop_types": ["graph_network"], "file": "graph_network.svg", "accent_color": "#38BDF8"},
    {"id": "linked_list", "name": "Linked List Nodes", "category": "coding", "domains": ["programming", "computer_science"], "keywords": ["linked list", "next pointer", "head", "tail", "cycle", "reverse list", "node"], "prop_types": ["linked_list"], "file": "linked_list.svg", "accent_color": "#F59E0B"},
    # Additional Motion & Travel
    {"id": "airplane", "name": "Jet Airplane", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["plane", "airplane", "jet", "flight", "flies", "flying", "tailwind", "headwind", "airport"], "prop_types": ["airplane"], "file": "airplane.svg", "accent_color": "#38BDF8"},
    {"id": "boat", "name": "River Boat", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["boat", "ship", "kayak", "canoe", "river", "stream", "current", "upstream", "downstream"], "prop_types": ["boat"], "file": "boat.svg", "accent_color": "#0EA5E9"},
    {"id": "runner", "name": "Sprint Runner", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["runner", "jogger", "person", "walks", "walking", "runs", "running", "marathon", "sprint", "hiker"], "prop_types": ["runner"], "file": "runner.svg", "accent_color": "#F97316"},
    {"id": "bus", "name": "Transit Bus", "category": "motion", "domains": ["physics", "math", "word_problem"], "keywords": ["bus", "buses", "shuttle", "passengers", "commuter"], "prop_types": ["bus"], "file": "bus.svg", "accent_color": "#FACC15"},
    # Additional Physics & Engineering
    {"id": "pulley", "name": "Pulley & Tension", "category": "physics", "domains": ["physics"], "keywords": ["pulley", "tension", "rope", "string", "atwood", "elevator", "lift", "cable"], "prop_types": ["pulley"], "file": "pulley.svg", "accent_color": "#94A3B8"},
    {"id": "inclined_plane", "name": "Inclined Plane Ramp", "category": "physics", "domains": ["physics", "math"], "keywords": ["ramp", "incline", "inclined", "inclined plane", "slope", "sliding", "wedge"], "prop_types": ["inclined_plane"], "file": "inclined_plane.svg", "accent_color": "#F59E0B"},
    {"id": "gear", "name": "Torque & Rotation Gear", "category": "physics", "domains": ["physics", "math"], "keywords": ["gear", "torque", "angular", "rotation", "rotational", "rpm", "wheel", "inertia", "rad/s"], "prop_types": ["gear"], "file": "gear.svg", "accent_color": "#A855F7"},
    {"id": "thermometer", "name": "Thermodynamics Gauge", "category": "physics", "domains": ["physics", "word_problem"], "keywords": ["temperature", "celsius", "fahrenheit", "kelvin", "heat", "thermal", "cooling", "boiling", "freezing"], "prop_types": ["thermometer"], "file": "thermometer.svg", "accent_color": "#EF4444"},
    {"id": "atom", "name": "Atomic & Half-Life Model", "category": "physics", "domains": ["physics", "math"], "keywords": ["atom", "electron", "proton", "quantum", "nuclear", "radioactive", "half-life", "decay", "isotope"], "prop_types": ["atom"], "file": "atom.svg", "accent_color": "#06B6D4"},
    # Additional Geometry & 3D Solids
    {"id": "circle_compass", "name": "Circle & Radius", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["circle", "circumference", "diameter", "arc", "sector", "chord", "pi", "circular"], "prop_types": ["circle_compass"], "file": "circle_compass.svg", "accent_color": "#38BDF8"},
    {"id": "sphere_3d", "name": "3D Sphere", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["sphere", "spherical", "globe", "hemisphere", "orb"], "prop_types": ["sphere_3d"], "file": "sphere_3d.svg", "accent_color": "#6366F1"},
    {"id": "cone_3d", "name": "3D Cone Solid", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["cone", "conical", "funnel", "pyramid", "slant height"], "prop_types": ["cone_3d"], "file": "cone_3d.svg", "accent_color": "#EC4899"},
    {"id": "cube_3d", "name": "3D Cube & Prism", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["cube", "cubic", "prism", "rectangular prism", "cuboid"], "prop_types": ["cube_3d"], "file": "cube_3d.svg", "accent_color": "#14B8A6"},
    {"id": "ladder_wall", "name": "Ladder Against Wall", "category": "geometry", "domains": ["math", "word_problem"], "keywords": ["ladder", "leans", "leaning", "vertical wall", "elevation"], "prop_types": ["ladder_wall"], "file": "ladder_wall.svg", "accent_color": "#F59E0B"},
    # Probability, Statistics & Finance
    {"id": "dice", "name": "Probability Dice", "category": "statistics", "domains": ["math", "word_problem"], "keywords": ["dice", "die", "roll", "rolling", "probability", "chance", "odds", "random", "outcome"], "prop_types": ["dice"], "file": "dice.svg", "accent_color": "#F43F5E"},
    {"id": "playing_card", "name": "Playing Card & Combinations", "category": "statistics", "domains": ["math", "word_problem"], "keywords": ["card", "cards", "deck", "ace", "spade", "combination", "permutation", "factorial", "choose"], "prop_types": ["playing_card"], "file": "playing_card.svg", "accent_color": "#EF4444"},
    {"id": "bar_chart", "name": "Statistics Bar Chart", "category": "statistics", "domains": ["math"], "keywords": ["mean", "median", "mode", "variance", "statistics", "histogram", "data", "regression", "summary", "anova"], "prop_types": ["bar_chart"], "file": "bar_chart.svg", "accent_color": "#38BDF8"},
    {"id": "bell_curve", "name": "Normal Distribution Curve", "category": "statistics", "domains": ["math"], "keywords": ["normal", "gaussian", "z-score", "z_score", "standard deviation", "stddev", "binomial", "distribution", "bell curve"], "prop_types": ["bell_curve"], "file": "bell_curve.svg", "accent_color": "#8B5CF6"},
    {"id": "piggy_bank", "name": "Savings & Compound Interest", "category": "word_problem", "domains": ["math", "word_problem"], "keywords": ["bank", "savings", "compound interest", "simple interest", "loan", "mortgage", "account", "deposit", "principal", "rate"], "prop_types": ["piggy_bank"], "file": "piggy_bank.svg", "accent_color": "#EC4899"},
    # Additional Word Problems & Everyday
    {"id": "ticket", "name": "Event Admission Ticket", "category": "word_problem", "domains": ["math", "word_problem"], "keywords": ["ticket", "tickets", "theater", "concert", "movie", "admission", "adult", "student"], "prop_types": ["ticket"], "file": "ticket.svg", "accent_color": "#F59E0B"},
    {"id": "pizza_fraction", "name": "Fractions & Proportions", "category": "word_problem", "domains": ["math", "word_problem"], "keywords": ["pizza", "slice", "slices", "fraction", "ratio", "proportion", "share", "split", "percent", "percentage"], "prop_types": ["pizza_fraction"], "file": "pizza_fraction.svg", "accent_color": "#F97316"},
    {"id": "house_building", "name": "Building & Tower Height", "category": "word_problem", "domains": ["math", "word_problem", "physics"], "keywords": ["building", "tower", "house", "roof", "shadow", "flagpole", "bridge", "tall", "skyscraper"], "prop_types": ["house_building"], "file": "house_building.svg", "accent_color": "#60A5FA"},
]


_BUILTIN_SVGS: Dict[str, str] = {
    "apple.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<ellipse cx="47" cy="68" rx="28" ry="34" fill="#DC2626" stroke="#991B1B" stroke-width="3"/>'
        '<ellipse cx="73" cy="68" rx="28" ry="34" fill="#EF4444" stroke="#991B1B" stroke-width="3"/>'
        '<circle cx="60" cy="72" r="24" fill="#E11D48"/>'
        '<path d="M 34 55 Q 38 44 48 44" fill="none" stroke="#FCA5A5" stroke-width="4" stroke-linecap="round"/>'
        '<line x1="60" y1="38" x2="64" y2="18" stroke="#78350F" stroke-width="5" stroke-linecap="round"/>'
        '<ellipse cx="78" cy="24" rx="14" ry="7" transform="rotate(-24 78 24)" fill="#22C55E" stroke="#15803D" stroke-width="2"/>'
        '</svg>'
    ),
    "orange.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="66" r="38" fill="#F97316" stroke="#C2410C" stroke-width="3"/>'
        '<path d="M 38 48 Q 45 36 58 36" fill="none" stroke="#FDBA74" stroke-width="4.5" stroke-linecap="round"/>'
        '<circle cx="74" cy="76" r="2.5" fill="#EA580C"/>'
        '<circle cx="82" cy="66" r="2.5" fill="#EA580C"/>'
        '<circle cx="68" cy="86" r="2.5" fill="#EA580C"/>'
        '<circle cx="46" cy="78" r="2.5" fill="#EA580C"/>'
        '<circle cx="60" cy="28" r="5" fill="#15803D"/>'
        '<ellipse cx="44" cy="22" rx="14" ry="6.5" transform="rotate(20 44 22)" fill="#22C55E" stroke="#15803D" stroke-width="2"/>'
        '</svg>'
    ),
    "fruit_mix.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 110">'
        '<ellipse cx="36" cy="64" rx="20" ry="25" fill="#DC2626" stroke="#991B1B" stroke-width="2.5"/>'
        '<ellipse cx="52" cy="64" rx="20" ry="25" fill="#EF4444" stroke="#991B1B" stroke-width="2.5"/>'
        '<line x1="44" y1="40" x2="46" y2="26" stroke="#78350F" stroke-width="4" stroke-linecap="round"/>'
        '<ellipse cx="56" cy="30" rx="10" ry="5" transform="rotate(-22 56 30)" fill="#22C55E"/>'
        '<circle cx="96" cy="64" r="27" fill="#F97316" stroke="#C2410C" stroke-width="2.5"/>'
        '<circle cx="96" cy="37" r="4" fill="#15803D"/>'
        '<ellipse cx="84" cy="32" rx="10" ry="5" transform="rotate(22 84 32)" fill="#22C55E"/>'
        '</svg>'
    ),
    "crate_box.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 120">'
        '<polygon points="18,36 122,36 106,18 34,18" fill="#B45309" stroke="#F59E0B" stroke-width="2.5"/>'
        '<rect x="18" y="36" width="104" height="68" rx="6" fill="#92400E" stroke="#F59E0B" stroke-width="3"/>'
        '<line x1="18" y1="58" x2="122" y2="58" stroke="#78350F" stroke-width="2.5"/>'
        '<line x1="18" y1="82" x2="122" y2="82" stroke="#78350F" stroke-width="2.5"/>'
        '<rect x="38" y="54" width="64" height="30" rx="5" fill="#FEF3C7" stroke="#D97706" stroke-width="2"/>'
        '<line x1="48" y1="69" x2="92" y2="69" stroke="#78350F" stroke-width="3" stroke-linecap="round"/>'
        '</svg>'
    ),
    "knight.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<path d="M 60 14 L 98 28 L 94 70 Q 90 96 60 108 Q 30 96 26 70 L 22 28 Z" fill="#1E3A8A" stroke="#60A5FA" stroke-width="3.5"/>'
        '<path d="M 60 22 L 88 33 L 85 68 Q 82 88 60 98 Z" fill="#2563EB"/>'
        '<polygon points="60,36 66,52 82,52 69,62 74,78 60,68 46,78 51,62 38,52 54,52" fill="#FACC15"/>'
        '</svg>'
    ),
    "lightbulb.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="48" r="28" fill="#FACC15" stroke="#CA8A04" stroke-width="3"/>'
        '<rect x="46" y="74" width="28" height="14" rx="4" fill="#94A3B8" stroke="#475569" stroke-width="2.5"/>'
        '<rect x="50" y="90" width="20" height="8" rx="3" fill="#64748B"/>'
        '<line x1="60" y1="8" x2="60" y2="16" stroke="#FDE047" stroke-width="3.5" stroke-linecap="round"/>'
        '<line x1="22" y1="48" x2="30" y2="48" stroke="#FDE047" stroke-width="3.5" stroke-linecap="round"/>'
        '<line x1="90" y1="48" x2="98" y2="48" stroke="#FDE047" stroke-width="3.5" stroke-linecap="round"/>'
        '<line x1="32" y1="22" x2="38" y2="28" stroke="#FDE047" stroke-width="3.5" stroke-linecap="round"/>'
        '<line x1="88" y1="22" x2="82" y2="28" stroke="#FDE047" stroke-width="3.5" stroke-linecap="round"/>'
        '</svg>'
    ),
    "car.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<rect x="16" y="46" width="128" height="28" rx="10" fill="#0284C7" stroke="#38BDF8" stroke-width="3"/>'
        '<polygon points="38,46 54,22 106,22 122,46" fill="#0369A1" stroke="#38BDF8" stroke-width="3"/>'
        '<polygon points="48,44 58,28 78,28 78,44" fill="#BAE6FD"/>'
        '<polygon points="84,44 84,28 102,28 112,44" fill="#BAE6FD"/>'
        '<circle cx="44" cy="76" r="14" fill="#0F172A" stroke="#94A3B8" stroke-width="3.5"/>'
        '<circle cx="44" cy="76" r="5" fill="#CBD5E1"/>'
        '<circle cx="116" cy="76" r="14" fill="#0F172A" stroke="#94A3B8" stroke-width="3.5"/>'
        '<circle cx="116" cy="76" r="5" fill="#CBD5E1"/>'
        '<rect x="136" y="52" width="8" height="8" rx="2" fill="#FEF08A"/>'
        '</svg>'
    ),
    "train.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<line x1="8" y1="86" x2="152" y2="86" stroke="#64748B" stroke-width="4"/>'
        '<rect x="20" y="34" width="112" height="40" rx="8" fill="#D97706" stroke="#FCD34D" stroke-width="3"/>'
        '<polygon points="132,34 148,50 148,74 132,74" fill="#F59E0B" stroke="#FCD34D" stroke-width="2.5"/>'
        '<rect x="30" y="42" width="22" height="16" rx="3" fill="#FEF3C7"/>'
        '<rect x="60" y="42" width="22" height="16" rx="3" fill="#FEF3C7"/>'
        '<rect x="90" y="42" width="22" height="16" rx="3" fill="#FEF3C7"/>'
        '<circle cx="40" cy="78" r="9" fill="#0F172A" stroke="#CBD5E1" stroke-width="3"/>'
        '<circle cx="80" cy="78" r="9" fill="#0F172A" stroke="#CBD5E1" stroke-width="3"/>'
        '<circle cx="120" cy="78" r="9" fill="#0F172A" stroke="#CBD5E1" stroke-width="3"/>'
        '</svg>'
    ),
    "rocket.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 140">'
        '<path d="M 60 10 Q 82 36 82 86 L 38 86 Q 38 36 60 10 Z" fill="#E2E8F0" stroke="#94A3B8" stroke-width="3"/>'
        '<polygon points="60,10 74,34 46,34" fill="#EC4899"/>'
        '<circle cx="60" cy="56" r="12" fill="#38BDF8" stroke="#0369A1" stroke-width="3"/>'
        '<polygon points="38,68 18,92 38,88" fill="#EC4899"/>'
        '<polygon points="82,68 102,92 82,88" fill="#EC4899"/>'
        '<polygon points="48,88 72,88 60,126" fill="#F97316"/>'
        '<polygon points="53,88 67,88 60,114" fill="#FACC15"/>'
        '</svg>'
    ),
    "bicycle.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<circle cx="40" cy="68" r="22" fill="none" stroke="#22C55E" stroke-width="4.5"/>'
        '<circle cx="120" cy="68" r="22" fill="none" stroke="#22C55E" stroke-width="4.5"/>'
        '<polygon points="40,68 74,68 96,38 62,38" fill="none" stroke="#38BDF8" stroke-width="4"/>'
        '<line x1="96" y1="38" x2="120" y2="68" stroke="#38BDF8" stroke-width="4"/>'
        '<line x1="90" y1="26" x2="106" y2="26" stroke="#F8FAFC" stroke-width="4" stroke-linecap="round"/>'
        '<line x1="54" y1="30" x2="68" y2="30" stroke="#F8FAFC" stroke-width="4" stroke-linecap="round"/>'
        '</svg>'
    ),
    "ball.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="38" fill="#F97316" stroke="#EA580C" stroke-width="3.5"/>'
        '<path d="M 28 46 Q 60 60 92 46" fill="none" stroke="#7C2D12" stroke-width="3"/>'
        '<path d="M 28 74 Q 60 60 92 74" fill="none" stroke="#7C2D12" stroke-width="3"/>'
        '<line x1="60" y1="22" x2="60" y2="98" stroke="#7C2D12" stroke-width="3"/>'
        '<path d="M 40 36 Q 48 28 58 28" fill="none" stroke="#FED7AA" stroke-width="3.5" stroke-linecap="round"/>'
        '</svg>'
    ),
    "force_block.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 110">'
        '<line x1="10" y1="88" x2="150" y2="88" stroke="#64748B" stroke-width="4"/>'
        '<rect x="44" y="40" width="52" height="46" rx="6" fill="#4F46E5" stroke="#818CF8" stroke-width="3"/>'
        '<line x1="96" y1="63" x2="140" y2="63" stroke="#22C55E" stroke-width="5" stroke-linecap="round"/>'
        '<polygon points="146,63 134,55 134,71" fill="#22C55E"/>'
        '<line x1="70" y1="40" x2="70" y2="14" stroke="#38BDF8" stroke-width="4" stroke-linecap="round"/>'
        '<polygon points="70,8 63,19 77,19" fill="#38BDF8"/>'
        '</svg>'
    ),
    "spring.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<rect x="12" y="20" width="12" height="60" fill="#64748B"/>'
        '<polyline points="24,50 36,50 44,28 56,72 68,28 80,72 92,28 104,72 112,50 120,50" fill="none" stroke="#A855F7" stroke-width="4.5" stroke-linejoin="round"/>'
        '<rect x="120" y="32" width="28" height="36" rx="5" fill="#7C3AED" stroke="#C4B5FD" stroke-width="2.5"/>'
        '</svg>'
    ),
    "pendulum.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 130">'
        '<line x1="22" y1="16" x2="98" y2="16" stroke="#94A3B8" stroke-width="5" stroke-linecap="round"/>'
        '<line x1="60" y1="16" x2="88" y2="88" stroke="#CBD5E1" stroke-width="3"/>'
        '<line x1="60" y1="16" x2="60" y2="100" stroke="#475569" stroke-width="2" stroke-dasharray="5,5"/>'
        '<path d="M 32 90 Q 60 112 88 90" fill="none" stroke="#2DD4BF" stroke-width="2.5" stroke-dasharray="4,4"/>'
        '<circle cx="88" cy="88" r="14" fill="#14B8A6" stroke="#99F6E4" stroke-width="3"/>'
        '</svg>'
    ),
    "circuit.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 110">'
        '<rect x="24" y="24" width="112" height="62" rx="4" fill="none" stroke="#38BDF8" stroke-width="3.5"/>'
        '<rect x="14" y="42" width="20" height="26" fill="#0F172A"/>'
        '<line x1="16" y1="48" x2="32" y2="48" stroke="#FACC15" stroke-width="4"/>'
        '<line x1="20" y1="58" x2="28" y2="58" stroke="#FACC15" stroke-width="3"/>'
        '<rect x="54" y="14" width="52" height="20" fill="#0F172A"/>'
        '<polyline points="54,24 62,14 72,34 82,14 92,34 100,24 106,24" fill="none" stroke="#F97316" stroke-width="3.5" stroke-linejoin="round"/>'
        '</svg>'
    ),
    "wave.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<line x1="10" y1="50" x2="150" y2="50" stroke="#475569" stroke-width="2" stroke-dasharray="4,4"/>'
        '<path d="M 12 50 Q 29 12 46 50 T 80 50 T 114 50 T 148 50" fill="none" stroke="#06B6D4" stroke-width="4.5" stroke-linecap="round"/>'
        '<circle cx="29" cy="31" r="4.5" fill="#FACC15"/>'
        '<circle cx="97" cy="31" r="4.5" fill="#FACC15"/>'
        '<line x1="29" y1="22" x2="97" y2="22" stroke="#FACC15" stroke-width="2"/>'
        '</svg>'
    ),
    "magnet.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<path d="M 30 28 L 30 68 A 30 30 0 0 0 90 68 L 90 28" fill="none" stroke="#EF4444" stroke-width="18" stroke-linecap="butt"/>'
        '<rect x="21" y="20" width="18" height="16" fill="#E2E8F0"/>'
        '<rect x="81" y="20" width="18" height="16" fill="#3B82F6"/>'
        '</svg>'
    ),
    "right_triangle.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 115">'
        '<polygon points="24,94 24,22 118,94" fill="#0EA5E9" fill-opacity="0.22" stroke="#38BDF8" stroke-width="4" stroke-linejoin="round"/>'
        '<rect x="24" y="78" width="16" height="16" fill="none" stroke="#FACC15" stroke-width="3"/>'
        '<line x1="24" y1="22" x2="118" y2="94" stroke="#F43F5E" stroke-width="4"/>'
        '</svg>'
    ),
    "rectangle_plot.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 110">'
        '<rect x="20" y="24" width="110" height="66" rx="4" fill="#10B981" fill-opacity="0.2" stroke="#10B981" stroke-width="4"/>'
        '<line x1="48" y1="24" x2="48" y2="90" stroke="#10B981" stroke-width="1.5" stroke-opacity="0.45"/>'
        '<line x1="75" y1="24" x2="75" y2="90" stroke="#10B981" stroke-width="1.5" stroke-opacity="0.45"/>'
        '<line x1="102" y1="24" x2="102" y2="90" stroke="#10B981" stroke-width="1.5" stroke-opacity="0.45"/>'
        '<line x1="20" y1="46" x2="130" y2="46" stroke="#10B981" stroke-width="1.5" stroke-opacity="0.45"/>'
        '<line x1="20" y1="68" x2="130" y2="68" stroke="#10B981" stroke-width="1.5" stroke-opacity="0.45"/>'
        '</svg>'
    ),
    "cylinder_3d.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 130">'
        '<rect x="26" y="28" width="68" height="72" fill="#8B5CF6" fill-opacity="0.24"/>'
        '<line x1="26" y1="28" x2="26" y2="100" stroke="#A78BFA" stroke-width="3.5"/>'
        '<line x1="94" y1="28" x2="94" y2="100" stroke="#A78BFA" stroke-width="3.5"/>'
        '<ellipse cx="60" cy="28" rx="34" ry="12" fill="#7C3AED" fill-opacity="0.45" stroke="#C4B5FD" stroke-width="3"/>'
        '<ellipse cx="60" cy="100" rx="34" ry="12" fill="#7C3AED" fill-opacity="0.3" stroke="#A78BFA" stroke-width="3"/>'
        '<line x1="60" y1="28" x2="94" y2="28" stroke="#FACC15" stroke-width="2.5"/>'
        '</svg>'
    ),
    "parabola_graph.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 115">'
        '<line x1="16" y1="92" x2="128" y2="92" stroke="#64748B" stroke-width="2.5"/>'
        '<line x1="70" y1="14" x2="70" y2="104" stroke="#64748B" stroke-width="2.5"/>'
        '<path d="M 24 22 Q 70 126 116 22" fill="none" stroke="#38BDF8" stroke-width="4" stroke-linecap="round"/>'
        '<circle cx="70" cy="74" r="6" fill="#FACC15"/>'
        '<circle cx="44" cy="92" r="5" fill="#4ADE80"/>'
        '<circle cx="96" cy="92" r="5" fill="#4ADE80"/>'
        '</svg>'
    ),
    "matrix_grid.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 110">'
        '<path d="M 32 16 L 18 16 L 18 94 L 32 94" fill="none" stroke="#E879F9" stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 108 16 L 122 16 L 122 94 L 108 94" fill="none" stroke="#E879F9" stroke-width="4.5" stroke-linecap="round"/>'
        '<rect x="36" y="24" width="28" height="24" rx="5" fill="#38BDF8" fill-opacity="0.3" stroke="#38BDF8" stroke-width="2"/>'
        '<rect x="76" y="24" width="28" height="24" rx="5" fill="#A855F7" fill-opacity="0.3" stroke="#A855F7" stroke-width="2"/>'
        '<rect x="36" y="60" width="28" height="24" rx="5" fill="#A855F7" fill-opacity="0.3" stroke="#A855F7" stroke-width="2"/>'
        '<rect x="76" y="60" width="28" height="24" rx="5" fill="#38BDF8" fill-opacity="0.3" stroke="#38BDF8" stroke-width="2"/>'
        '</svg>'
    ),
    "balance_scale.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 115">'
        '<polygon points="75,38 56,96 94,96" fill="#475569" stroke="#94A3B8" stroke-width="3"/>'
        '<line x1="22" y1="38" x2="128" y2="38" stroke="#E2E8F0" stroke-width="5" stroke-linecap="round"/>'
        '<line x1="30" y1="38" x2="18" y2="68" stroke="#94A3B8" stroke-width="2.5"/>'
        '<line x1="30" y1="38" x2="42" y2="68" stroke="#94A3B8" stroke-width="2.5"/>'
        '<path d="M 12 68 A 18 12 0 0 0 48 68 Z" fill="#38BDF8" stroke="#7DD3FC" stroke-width="2"/>'
        '<line x1="120" y1="38" x2="108" y2="68" stroke="#94A3B8" stroke-width="2.5"/>'
        '<line x1="120" y1="38" x2="132" y2="68" stroke="#94A3B8" stroke-width="2.5"/>'
        '<path d="M 102 68 A 18 12 0 0 0 138 68 Z" fill="#F59E0B" stroke="#FCD34D" stroke-width="2"/>'
        '</svg>'
    ),
    "water_tank.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 120">'
        '<rect x="30" y="34" width="80" height="72" rx="6" fill="none" stroke="#38BDF8" stroke-width="4"/>'
        '<rect x="34" y="64" width="72" height="38" rx="3" fill="#0284C7" fill-opacity="0.7"/>'
        '<rect x="10" y="20" width="38" height="10" rx="3" fill="#F59E0B"/>'
        '<rect x="38" y="20" width="10" height="22" rx="2" fill="#F59E0B"/>'
        '<rect x="92" y="20" width="38" height="10" rx="3" fill="#06B6D4"/>'
        '<rect x="92" y="20" width="10" height="22" rx="2" fill="#06B6D4"/>'
        '</svg>'
    ),
    "beaker.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 125">'
        '<path d="M 32 20 L 88 20 L 84 102 Q 84 110 76 110 L 44 110 Q 36 110 36 102 Z" fill="none" stroke="#94A3B8" stroke-width="4"/>'
        '<path d="M 38 64 L 82 64 L 80 100 Q 80 106 74 106 L 46 106 Q 40 106 40 100 Z" fill="#10B981" fill-opacity="0.7"/>'
        '<circle cx="52" cy="84" r="4" fill="#A7F3D0"/>'
        '<circle cx="68" cy="76" r="3" fill="#A7F3D0"/>'
        '<circle cx="60" cy="94" r="3.5" fill="#A7F3D0"/>'
        '</svg>'
    ),
    "coin.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="42" fill="#FACC15" stroke="#CA8A04" stroke-width="4"/>'
        '<circle cx="60" cy="60" r="32" fill="#EAB308" stroke="#FEF08A" stroke-width="2"/>'
        '<polygon points="60,36 66,52 82,52 69,62 74,78 60,68 46,78 51,62 38,52 54,52" fill="#FEF9C3"/>'
        '</svg>'
    ),
    "clock.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="42" fill="#0F172A" stroke="#38BDF8" stroke-width="4.5"/>'
        '<line x1="60" y1="60" x2="60" y2="32" stroke="#F8FAFC" stroke-width="4.5" stroke-linecap="round"/>'
        '<line x1="60" y1="60" x2="82" y2="68" stroke="#FACC15" stroke-width="4" stroke-linecap="round"/>'
        '<circle cx="60" cy="60" r="5" fill="#38BDF8"/>'
        '</svg>'
    ),
    "array_cells.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90">'
        '<rect x="12" y="24" width="30" height="36" rx="5" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '<rect x="46" y="24" width="30" height="36" rx="5" fill="#0284C7" stroke="#7DD3FC" stroke-width="3"/>'
        '<rect x="80" y="24" width="30" height="36" rx="5" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '<rect x="114" y="24" width="30" height="36" rx="5" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '<polygon points="61,66 54,78 68,78" fill="#4ADE80"/>'
        '</svg>'
    ),
    "hash_map.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 110">'
        '<rect x="16" y="16" width="44" height="22" rx="5" fill="#6D28D9" stroke="#C4B5FD" stroke-width="2"/>'
        '<rect x="16" y="44" width="44" height="22" rx="5" fill="#4C1D95" stroke="#A78BFA" stroke-width="2"/>'
        '<rect x="16" y="72" width="44" height="22" rx="5" fill="#4C1D95" stroke="#A78BFA" stroke-width="2"/>'
        '<rect x="90" y="16" width="44" height="22" rx="5" fill="#0369A1" stroke="#7DD3FC" stroke-width="2"/>'
        '<rect x="90" y="44" width="44" height="22" rx="5" fill="#0F172A" stroke="#38BDF8" stroke-width="2"/>'
        '<rect x="90" y="72" width="44" height="22" rx="5" fill="#0F172A" stroke="#38BDF8" stroke-width="2"/>'
        '<line x1="60" y1="27" x2="88" y2="27" stroke="#FACC15" stroke-width="3"/>'
        '<line x1="60" y1="55" x2="88" y2="55" stroke="#94A3B8" stroke-width="2.5"/>'
        '<line x1="60" y1="83" x2="88" y2="83" stroke="#94A3B8" stroke-width="2.5"/>'
        '</svg>'
    ),
    "stack_frames.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<path d="M 24 20 L 24 102 L 96 102 L 96 20" fill="none" stroke="#64748B" stroke-width="4" stroke-linecap="round"/>'
        '<rect x="32" y="76" width="56" height="18" rx="4" fill="#065F46" stroke="#34D399" stroke-width="2"/>'
        '<rect x="32" y="52" width="56" height="18" rx="4" fill="#047857" stroke="#34D399" stroke-width="2"/>'
        '<rect x="32" y="28" width="56" height="18" rx="4" fill="#10B981" stroke="#A7F3D0" stroke-width="2.5"/>'
        '</svg>'
    ),
    "binary_tree.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 120">'
        '<line x1="70" y1="24" x2="40" y2="58" stroke="#64748B" stroke-width="3"/>'
        '<line x1="70" y1="24" x2="100" y2="58" stroke="#64748B" stroke-width="3"/>'
        '<line x1="40" y1="58" x2="22" y2="94" stroke="#64748B" stroke-width="2.5"/>'
        '<line x1="40" y1="58" x2="56" y2="94" stroke="#64748B" stroke-width="2.5"/>'
        '<line x1="100" y1="58" x2="118" y2="94" stroke="#64748B" stroke-width="2.5"/>'
        '<circle cx="70" cy="24" r="13" fill="#22C55E" stroke="#BBF7D0" stroke-width="2.5"/>'
        '<circle cx="40" cy="58" r="11" fill="#0EA5E9" stroke="#BAE6FD" stroke-width="2.5"/>'
        '<circle cx="100" cy="58" r="11" fill="#0EA5E9" stroke="#BAE6FD" stroke-width="2.5"/>'
        '<circle cx="22" cy="94" r="9" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '<circle cx="56" cy="94" r="9" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '<circle cx="118" cy="94" r="9" fill="#1E293B" stroke="#38BDF8" stroke-width="2.5"/>'
        '</svg>'
    ),
    "graph_network.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 120">'
        '<line x1="28" y1="60" x2="66" y2="26" stroke="#38BDF8" stroke-width="3"/>'
        '<line x1="28" y1="60" x2="68" y2="92" stroke="#64748B" stroke-width="2.5"/>'
        '<line x1="66" y1="26" x2="114" y2="56" stroke="#38BDF8" stroke-width="3"/>'
        '<line x1="68" y1="92" x2="114" y2="56" stroke="#64748B" stroke-width="2.5"/>'
        '<line x1="66" y1="26" x2="68" y2="92" stroke="#475569" stroke-width="2"/>'
        '<circle cx="28" cy="60" r="12" fill="#0284C7" stroke="#7DD3FC" stroke-width="2.5"/>'
        '<circle cx="66" cy="26" r="12" fill="#22C55E" stroke="#BBF7D0" stroke-width="2.5"/>'
        '<circle cx="68" cy="92" r="11" fill="#1E293B" stroke="#94A3B8" stroke-width="2.5"/>'
        '<circle cx="114" cy="56" r="12" fill="#F59E0B" stroke="#FDE68A" stroke-width="2.5"/>'
        '</svg>'
    ),
    "linked_list.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 80">'
        '<rect x="10" y="24" width="34" height="30" rx="5" fill="#1E293B" stroke="#F59E0B" stroke-width="2.5"/>'
        '<line x1="32" y1="24" x2="32" y2="54" stroke="#F59E0B" stroke-width="2"/>'
        '<line x1="44" y1="39" x2="60" y2="39" stroke="#38BDF8" stroke-width="3"/>'
        '<polygon points="64,39 56,34 56,44" fill="#38BDF8"/>'
        '<rect x="64" y="24" width="34" height="30" rx="5" fill="#1E293B" stroke="#F59E0B" stroke-width="2.5"/>'
        '<line x1="86" y1="24" x2="86" y2="54" stroke="#F59E0B" stroke-width="2"/>'
        '<line x1="98" y1="39" x2="114" y2="39" stroke="#38BDF8" stroke-width="3"/>'
        '<polygon points="118,39 110,34 110,44" fill="#38BDF8"/>'
        '<rect x="118" y="24" width="34" height="30" rx="5" fill="#1E293B" stroke="#22C55E" stroke-width="2.5"/>'
        '<line x1="140" y1="24" x2="140" y2="54" stroke="#22C55E" stroke-width="2"/>'
        '</svg>'
    ),
    "airplane.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<ellipse cx="82" cy="52" rx="54" ry="12" fill="#E2E8F0" stroke="#94A3B8" stroke-width="2.5"/>'
        '<polygon points="62,48 92,16 106,16 90,48" fill="#38BDF8" stroke="#0284C7" stroke-width="2"/>'
        '<polygon points="62,56 92,88 106,88 90,56" fill="#0284C7" stroke="#38BDF8" stroke-width="2"/>'
        '<polygon points="28,48 16,28 28,28 42,48" fill="#0EA5E9"/>'
        '<ellipse cx="120" cy="49" rx="10" ry="5" fill="#0369A1"/>'
        '</svg>'
    ),
    "boat.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 110">'
        '<polygon points="24,66 136,66 120,90 40,90" fill="#0284C7" stroke="#7DD3FC" stroke-width="3"/>'
        '<line x1="76" y1="16" x2="76" y2="66" stroke="#CBD5E1" stroke-width="4"/>'
        '<polygon points="76,18 124,60 76,60" fill="#F8FAFC" stroke="#94A3B8" stroke-width="2"/>'
        '<polygon points="72,26 42,60 72,60" fill="#FACC15" stroke="#CA8A04" stroke-width="2"/>'
        '<path d="M 14 96 Q 34 88 54 96 T 94 96 T 134 96 T 150 96" fill="none" stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"/>'
        '</svg>'
    ),
    "runner.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="72" cy="24" r="11" fill="#F97316" stroke="#FDBA74" stroke-width="2.5"/>'
        '<line x1="68" y1="35" x2="54" y2="66" stroke="#38BDF8" stroke-width="7" stroke-linecap="round"/>'
        '<line x1="64" y1="42" x2="88" y2="48" stroke="#F97316" stroke-width="5" stroke-linecap="round"/>'
        '<line x1="62" y1="44" x2="38" y2="54" stroke="#F97316" stroke-width="5" stroke-linecap="round"/>'
        '<line x1="54" y1="66" x2="78" y2="82" stroke="#E2E8F0" stroke-width="5.5" stroke-linecap="round"/>'
        '<line x1="78" y1="82" x2="86" y2="104" stroke="#E2E8F0" stroke-width="5.5" stroke-linecap="round"/>'
        '<line x1="54" y1="66" x2="34" y2="86" stroke="#E2E8F0" stroke-width="5.5" stroke-linecap="round"/>'
        '<line x1="34" y1="86" x2="20" y2="96" stroke="#E2E8F0" stroke-width="5.5" stroke-linecap="round"/>'
        '</svg>'
    ),
    "bus.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<rect x="16" y="24" width="128" height="48" rx="8" fill="#EAB308" stroke="#FEF08A" stroke-width="3"/>'
        '<rect x="26" y="32" width="22" height="18" rx="3" fill="#BAE6FD"/>'
        '<rect x="54" y="32" width="22" height="18" rx="3" fill="#BAE6FD"/>'
        '<rect x="82" y="32" width="22" height="18" rx="3" fill="#BAE6FD"/>'
        '<rect x="110" y="32" width="24" height="18" rx="3" fill="#BAE6FD"/>'
        '<circle cx="44" cy="76" r="12" fill="#0F172A" stroke="#94A3B8" stroke-width="3"/>'
        '<circle cx="116" cy="76" r="12" fill="#0F172A" stroke="#94A3B8" stroke-width="3"/>'
        '</svg>'
    ),
    "pulley.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 130 130">'
        '<line x1="25" y1="14" x2="105" y2="14" stroke="#64748B" stroke-width="5"/>'
        '<line x1="65" y1="14" x2="65" y2="38" stroke="#94A3B8" stroke-width="4"/>'
        '<circle cx="65" cy="40" r="18" fill="#334155" stroke="#94A3B8" stroke-width="4"/>'
        '<circle cx="65" cy="40" r="5" fill="#FACC15"/>'
        '<line x1="47" y1="40" x2="47" y2="86" stroke="#F8FAFC" stroke-width="3"/>'
        '<line x1="83" y1="40" x2="83" y2="96" stroke="#F8FAFC" stroke-width="3"/>'
        '<rect x="33" y="86" width="28" height="24" rx="4" fill="#38BDF8" stroke="#BAE6FD" stroke-width="2"/>'
        '<rect x="69" y="96" width="28" height="22" rx="4" fill="#F97316" stroke="#FED7AA" stroke-width="2"/>'
        '</svg>'
    ),
    "inclined_plane.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 115">'
        '<polygon points="18,96 142,96 142,32" fill="#1E293B" stroke="#64748B" stroke-width="3.5" stroke-linejoin="round"/>'
        '<rect x="62" y="42" width="32" height="24" rx="4" transform="rotate(-27 78 54)" fill="#F59E0B" stroke="#FDE68A" stroke-width="2.5"/>'
        '<line x1="66" y1="54" x2="36" y2="70" stroke="#EF4444" stroke-width="3.5" stroke-linecap="round"/>'
        '<polygon points="32,72 42,72 38,63" fill="#EF4444"/>'
        '</svg>'
    ),
    "gear.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="32" fill="#7C3AED" stroke="#C4B5FD" stroke-width="4"/>'
        '<rect x="54" y="12" width="12" height="16" rx="3" fill="#A855F7"/>'
        '<rect x="54" y="92" width="12" height="16" rx="3" fill="#A855F7"/>'
        '<rect x="12" y="54" width="16" height="12" rx="3" fill="#A855F7"/>'
        '<rect x="92" y="54" width="16" height="12" rx="3" fill="#A855F7"/>'
        '<rect x="24" y="24" width="14" height="14" rx="3" transform="rotate(45 31 31)" fill="#A855F7"/>'
        '<rect x="82" y="82" width="14" height="14" rx="3" transform="rotate(45 89 89)" fill="#A855F7"/>'
        '<rect x="82" y="24" width="14" height="14" rx="3" transform="rotate(45 89 31)" fill="#A855F7"/>'
        '<rect x="24" y="82" width="14" height="14" rx="3" transform="rotate(45 31 89)" fill="#A855F7"/>'
        '<circle cx="60" cy="60" r="14" fill="#0F172A" stroke="#E9D5FF" stroke-width="3"/>'
        '</svg>'
    ),
    "thermometer.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 130">'
        '<rect x="38" y="14" width="24" height="74" rx="12" fill="#1E293B" stroke="#94A3B8" stroke-width="3.5"/>'
        '<circle cx="50" cy="98" r="20" fill="#EF4444" stroke="#FCA5A5" stroke-width="3"/>'
        '<rect x="44" y="38" width="12" height="52" rx="5" fill="#EF4444"/>'
        '<line x1="68" y1="28" x2="78" y2="28" stroke="#94A3B8" stroke-width="2.5"/>'
        '<line x1="68" y1="44" x2="78" y2="44" stroke="#94A3B8" stroke-width="2.5"/>'
        '<line x1="68" y1="60" x2="78" y2="60" stroke="#94A3B8" stroke-width="2.5"/>'
        '</svg>'
    ),
    "atom.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 130 130">'
        '<ellipse cx="65" cy="65" rx="48" ry="18" fill="none" stroke="#06B6D4" stroke-width="3"/>'
        '<ellipse cx="65" cy="65" rx="48" ry="18" transform="rotate(60 65 65)" fill="none" stroke="#38BDF8" stroke-width="3"/>'
        '<ellipse cx="65" cy="65" rx="48" ry="18" transform="rotate(-60 65 65)" fill="none" stroke="#A855F7" stroke-width="3"/>'
        '<circle cx="65" cy="65" r="11" fill="#FACC15" stroke="#FEF08A" stroke-width="2.5"/>'
        '<circle cx="113" cy="65" r="5" fill="#22D3EE"/>'
        '<circle cx="41" cy="24" r="5" fill="#C084FC"/>'
        '</svg>'
    ),
    "circle_compass.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="42" fill="#0EA5E9" fill-opacity="0.18" stroke="#38BDF8" stroke-width="4"/>'
        '<line x1="60" y1="60" x2="102" y2="60" stroke="#FACC15" stroke-width="3.5" stroke-linecap="round"/>'
        '<circle cx="60" cy="60" r="5" fill="#FACC15"/>'
        '<circle cx="102" cy="60" r="4.5" fill="#4ADE80"/>'
        '</svg>'
    ),
    "sphere_3d.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="42" fill="#4F46E5" fill-opacity="0.28" stroke="#818CF8" stroke-width="3.5"/>'
        '<ellipse cx="60" cy="60" rx="42" ry="14" fill="none" stroke="#A5B4FC" stroke-width="2.5"/>'
        '<ellipse cx="60" cy="60" rx="16" ry="42" fill="none" stroke="#A5B4FC" stroke-width="2" stroke-dasharray="4,4"/>'
        '<line x1="60" y1="60" x2="102" y2="60" stroke="#FACC15" stroke-width="3"/>'
        '<circle cx="60" cy="60" r="4.5" fill="#FACC15"/>'
        '</svg>'
    ),
    "cone_3d.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 130">'
        '<polygon points="60,16 22,98 98,98" fill="#EC4899" fill-opacity="0.24" stroke="#F472B6" stroke-width="3.5" stroke-linejoin="round"/>'
        '<ellipse cx="60" cy="98" rx="38" ry="12" fill="#DB2777" fill-opacity="0.35" stroke="#F472B6" stroke-width="3"/>'
        '<line x1="60" y1="16" x2="60" y2="98" stroke="#FACC15" stroke-width="2.5" stroke-dasharray="4,4"/>'
        '</svg>'
    ),
    "cube_3d.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 130 130">'
        '<polygon points="65,16 110,40 65,64 20,40" fill="#14B8A6" fill-opacity="0.45" stroke="#5EEAD4" stroke-width="3"/>'
        '<polygon points="20,40 65,64 65,112 20,88" fill="#0D9488" fill-opacity="0.35" stroke="#5EEAD4" stroke-width="3"/>'
        '<polygon points="110,40 65,64 65,112 110,88" fill="#0F766E" fill-opacity="0.4" stroke="#5EEAD4" stroke-width="3"/>'
        '</svg>'
    ),
    "ladder_wall.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 120">'
        '<rect x="18" y="16" width="14" height="86" fill="#475569" stroke="#94A3B8" stroke-width="2"/>'
        '<line x1="12" y1="102" x2="128" y2="102" stroke="#64748B" stroke-width="4"/>'
        '<line x1="34" y1="22" x2="102" y2="102" stroke="#F59E0B" stroke-width="4.5"/>'
        '<line x1="46" y1="22" x2="114" y2="102" stroke="#F59E0B" stroke-width="4.5"/>'
        '<line x1="44" y1="36" x2="58" y2="36" stroke="#FDE68A" stroke-width="3"/>'
        '<line x1="60" y1="54" x2="74" y2="54" stroke="#FDE68A" stroke-width="3"/>'
        '<line x1="76" y1="72" x2="90" y2="72" stroke="#FDE68A" stroke-width="3"/>'
        '<line x1="92" y1="90" x2="106" y2="90" stroke="#FDE68A" stroke-width="3"/>'
        '</svg>'
    ),
    "dice.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<rect x="20" y="20" width="80" height="80" rx="14" fill="#F8FAFC" stroke="#F43F5E" stroke-width="4"/>'
        '<circle cx="42" cy="42" r="7" fill="#0F172A"/>'
        '<circle cx="78" cy="42" r="7" fill="#0F172A"/>'
        '<circle cx="60" cy="60" r="7" fill="#F43F5E"/>'
        '<circle cx="42" cy="78" r="7" fill="#0F172A"/>'
        '<circle cx="78" cy="78" r="7" fill="#0F172A"/>'
        '</svg>'
    ),
    "playing_card.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 110 130">'
        '<rect x="20" y="14" width="70" height="102" rx="10" fill="#F8FAFC" stroke="#EF4444" stroke-width="3.5"/>'
        '<polygon points="55,36 74,65 55,94 36,65" fill="#EF4444"/>'
        '<circle cx="32" cy="28" r="4" fill="#EF4444"/>'
        '<circle cx="78" cy="102" r="4" fill="#EF4444"/>'
        '</svg>'
    ),
    "bar_chart.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 115">'
        '<line x1="18" y1="96" x2="136" y2="96" stroke="#94A3B8" stroke-width="3"/>'
        '<line x1="18" y1="18" x2="18" y2="96" stroke="#94A3B8" stroke-width="3"/>'
        '<rect x="28" y="60" width="20" height="36" rx="3" fill="#38BDF8"/>'
        '<rect x="56" y="34" width="20" height="62" rx="3" fill="#6366F1"/>'
        '<rect x="84" y="46" width="20" height="50" rx="3" fill="#22C55E"/>'
        '<rect x="112" y="24" width="20" height="72" rx="3" fill="#F59E0B"/>'
        '</svg>'
    ),
    "bell_curve.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 110">'
        '<line x1="14" y1="90" x2="146" y2="90" stroke="#64748B" stroke-width="3"/>'
        '<path d="M 16 88 C 46 88 56 22 80 22 C 104 22 114 88 144 88" fill="#8B5CF6" fill-opacity="0.28" stroke="#A78BFA" stroke-width="4"/>'
        '<line x1="80" y1="22" x2="80" y2="90" stroke="#FACC15" stroke-width="2.5" stroke-dasharray="4,4"/>'
        '</svg>'
    ),
    "piggy_bank.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 115">'
        '<ellipse cx="76" cy="64" rx="44" ry="30" fill="#EC4899" stroke="#F9A8D4" stroke-width="3"/>'
        '<ellipse cx="122" cy="66" rx="10" ry="12" fill="#DB2777" stroke="#F9A8D4" stroke-width="2.5"/>'
        '<rect x="52" y="88" width="12" height="16" rx="4" fill="#BE185D"/>'
        '<rect x="88" y="88" width="12" height="16" rx="4" fill="#BE185D"/>'
        '<line x1="64" y1="42" x2="88" y2="42" stroke="#0F172A" stroke-width="4" stroke-linecap="round"/>'
        '<circle cx="76" cy="22" r="10" fill="#FACC15" stroke="#CA8A04" stroke-width="2.5"/>'
        '<circle cx="102" cy="56" r="3.5" fill="#0F172A"/>'
        '</svg>'
    ),
    "ticket.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100">'
        '<rect x="16" y="22" width="128" height="56" rx="8" fill="#D97706" stroke="#FDE68A" stroke-width="3"/>'
        '<circle cx="16" cy="50" r="10" fill="#090D16"/>'
        '<circle cx="144" cy="50" r="10" fill="#090D16"/>'
        '<line x1="106" y1="24" x2="106" y2="76" stroke="#FEF3C7" stroke-width="2.5" stroke-dasharray="5,4"/>'
        '<polygon points="62,34 66,46 78,46 68,53 72,65 62,58 52,65 56,53 46,46 58,46" fill="#FEF08A"/>'
        '</svg>'
    ),
    "pizza_fraction.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<circle cx="60" cy="60" r="42" fill="#F59E0B" stroke="#D97706" stroke-width="6"/>'
        '<line x1="60" y1="18" x2="60" y2="102" stroke="#FEF3C7" stroke-width="2.5"/>'
        '<line x1="18" y1="60" x2="102" y2="60" stroke="#FEF3C7" stroke-width="2.5"/>'
        '<path d="M 60 60 L 60 18 A 42 42 0 0 1 102 60 Z" fill="#EF4444" fill-opacity="0.75" stroke="#FEF08A" stroke-width="3"/>'
        '<circle cx="44" cy="44" r="5" fill="#DC2626"/>'
        '<circle cx="44" cy="76" r="5" fill="#DC2626"/>'
        '<circle cx="76" cy="76" r="5" fill="#DC2626"/>'
        '</svg>'
    ),
    "house_building.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 130 130">'
        '<rect x="30" y="24" width="70" height="90" rx="4" fill="#1E3A8A" stroke="#60A5FA" stroke-width="3.5"/>'
        '<rect x="42" y="36" width="16" height="14" rx="2" fill="#BAE6FD"/>'
        '<rect x="72" y="36" width="16" height="14" rx="2" fill="#BAE6FD"/>'
        '<rect x="42" y="60" width="16" height="14" rx="2" fill="#FACC15"/>'
        '<rect x="72" y="60" width="16" height="14" rx="2" fill="#BAE6FD"/>'
        '<rect x="55" y="86" width="20" height="28" rx="2" fill="#38BDF8"/>'
        '</svg>'
    ),
}


def ensure_dataset_files() -> str:
    """Materializes all built-in SVG files and keeps manifest.json up to date."""
    os.makedirs(ASSETS_DIR, exist_ok=True)
    for fname, svg_content in _BUILTIN_SVGS.items():
        fpath = os.path.join(ASSETS_DIR, fname)
        if not os.path.exists(fpath) or os.path.getsize(fpath) == 0:
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(svg_content)

    existing_assets: List[Dict[str, Any]] = []
    if os.path.exists(MANIFEST_PATH):
        try:
            with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
                existing_assets = raw.get("assets", []) if isinstance(raw, dict) else []
        except Exception:
            existing_assets = []

    existing_ids = {str(a.get("id")) for a in existing_assets if isinstance(a, dict)}
    missing_builtins = [a for a in _BUILTIN_MANIFEST if a["id"] not in existing_ids]
    if not existing_assets or missing_builtins:
        merged = existing_assets + missing_builtins if existing_assets else list(_BUILTIN_MANIFEST)
        with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
            json.dump({"version": "1.1", "assets": merged}, f, indent=2)
    return ASSETS_DIR


class IllustrationDataset:
    """
    Loads, indexes, and searches the on-disk SVG/image illustration dataset.
    Used by both the Video Engine (Manim/Remotion/Canvas) and all Core Solving Engines.
    """

    def __init__(self) -> None:
        ensure_dataset_files()
        self.assets: Dict[str, IllustrationAsset] = {}
        self.prop_index: Dict[str, IllustrationAsset] = {}
        self._load()

    def _load(self) -> None:
        self.assets.clear()
        self.prop_index.clear()
        entries: List[Dict[str, Any]] = []
        if os.path.exists(MANIFEST_PATH):
            try:
                with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    entries = raw.get("assets", []) if isinstance(raw, dict) else []
            except Exception:
                entries = list(_BUILTIN_MANIFEST)
        else:
            entries = list(_BUILTIN_MANIFEST)

        known_files = set()
        for item in entries:
            fname = item.get("file", "")
            fpath = os.path.join(ASSETS_DIR, fname)
            if not os.path.exists(fpath):
                continue
            known_files.add(fname)
            asset = IllustrationAsset(
                id=str(item["id"]),
                name=str(item.get("name", item["id"])),
                category=str(item.get("category", "general")),
                domains=list(item.get("domains", [])),
                keywords=[k.lower() for k in item.get("keywords", [])],
                prop_types=[p.lower() for p in item.get("prop_types", [])],
                file=fname,
                accent_color=str(item.get("accent_color", "#38BDF8")),
                file_path=fpath,
                svg_url=f"/api/assets/illustrations/{fname}",
            )
            self.assets[asset.id] = asset
            for pt in asset.prop_types:
                self.prop_index[pt] = asset

        # Auto-discover any custom user-dropped .svg / .png illustrations
        if os.path.isdir(ASSETS_DIR):
            for fname in sorted(os.listdir(ASSETS_DIR)):
                if fname in known_files or not fname.lower().endswith((".svg", ".png")):
                    continue
                stem = os.path.splitext(fname)[0].lower()
                clean_id = re.sub(r"[^a-z0-9_]+", "_", stem).strip("_")
                if not clean_id or clean_id in self.assets:
                    continue
                fpath = os.path.join(ASSETS_DIR, fname)
                words = [w for w in clean_id.split("_") if len(w) >= 2]
                asset = IllustrationAsset(
                    id=clean_id,
                    name=clean_id.replace("_", " ").title(),
                    category="custom",
                    domains=["math", "physics", "logic", "programming", "word_problem"],
                    keywords=words,
                    prop_types=[clean_id],
                    file=fname,
                    accent_color="#38BDF8",
                    file_path=fpath,
                    svg_url=f"/api/assets/illustrations/{fname}",
                )
                self.assets[asset.id] = asset
                self.prop_index[clean_id] = asset

    def reload(self) -> int:
        self._load()
        return len(self.assets)

    def list_assets(self, category: Optional[str] = None, domain: Optional[str] = None) -> List[Dict[str, Any]]:
        out = []
        for a in self.assets.values():
            if category and a.category.lower() != category.lower():
                continue
            if domain and domain.lower() not in [d.lower() for d in a.domains]:
                continue
            out.append(a.to_dict())
        return out

    def get_asset(self, asset_id: str) -> Optional[IllustrationAsset]:
        return self.assets.get((asset_id or "").strip().lower())

    def get_asset_for_prop(self, prop_type: str) -> Optional[IllustrationAsset]:
        key = (prop_type or "").strip().lower()
        return self.prop_index.get(key) or self.assets.get(key)

    def match_illustrations(
        self,
        query: str,
        domain: Optional[str] = None,
        visual_type: Optional[str] = None,
        limit: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Matches the most relevant dataset illustrations for ANY problem statement,
        domain, or visual_type. Always returns clean serializable asset dicts.
        """
        low = (query or "").lower()
        dom = (domain or "").lower().strip()
        vt = (visual_type or "").lower().strip()

        # Direct visual_type hints
        vt_boost: Dict[str, List[str]] = {
            "geometry_pythagorean": ["right_triangle"],
            "geometry_rectangle": ["rectangle_plot"],
            "motion_race": ["train", "car"],
            "motion_convergence": ["car", "train", "bicycle"],
            "work_rate": ["water_tank"],
            "linear_balance": ["balance_scale", "coin"],
            "extremum_graph": ["parabola_graph", "ball"],
            "mixture_beakers": ["beaker"],
            "age_timeline": ["clock"],
            "balance_bars": ["balance_scale"],
            "array_bars": ["array_cells"],
            "logic_gates": ["knight", "lightbulb"],
            "truth_table": ["knight", "lightbulb"],
        }
        boosted_ids = set(vt_boost.get(vt, []))

        scored: List[tuple[int, IllustrationAsset]] = []
        for asset in self.assets.values():
            score = 0
            if asset.id in boosted_ids:
                score += 6
            if asset.id == "matrix_grid" and "[[" in low:
                score += 5
            for kw in asset.keywords:
                if len(kw) <= 2:
                    if kw in low:
                        score += 2
                elif re.search(rf"\b{re.escape(kw)}\b", low):
                    score += 4 if " " in kw else 3
            if dom and dom in [d.lower() for d in asset.domains]:
                score += 1
            if score >= 3:
                scored.append((score, asset))

        scored.sort(key=lambda pair: (-pair[0], pair[1].id))
        chosen = [a.to_dict() for _, a in scored[:limit]]

        # Domain default fallback if no strong keyword matched
        if not chosen:
            fallback_map = {
                "physics": ["force_block", "wave"],
                "logic": ["lightbulb", "knight"],
                "programming": ["array_cells", "stack_frames"],
                "computer_science": ["array_cells", "stack_frames"],
                "linear algebra": ["matrix_grid"],
                "geometry": ["right_triangle"],
                "calculus": ["parabola_graph"],
                "math": ["balance_scale"],
                "word_problem": ["balance_scale"],
            }
            for fid in fallback_map.get(dom, ["lightbulb"])[:limit]:
                if fid in self.assets:
                    chosen.append(self.assets[fid].to_dict())

        return chosen


_DATASET_SINGLETON: Optional[IllustrationDataset] = None


def get_illustration_dataset() -> IllustrationDataset:
    global _DATASET_SINGLETON
    if _DATASET_SINGLETON is None:
        _DATASET_SINGLETON = IllustrationDataset()
    return _DATASET_SINGLETON


def match_illustrations(
    query: str,
    domain: Optional[str] = None,
    visual_type: Optional[str] = None,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    return get_illustration_dataset().match_illustrations(query, domain=domain, visual_type=visual_type, limit=limit)
