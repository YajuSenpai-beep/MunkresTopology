# -*- coding: utf-8 -*-
"""Canonicalization of index display keys (extracted verbatim from
工程化/kp/index_quality_audit.py so mapping_full.json applies identically)."""
import re
import unicodedata

GREEK = {
    "π": "pi", "ω": "omega", "Ω": "Omega", "β": "beta", "ε": "epsilon",
    "σ": "sigma", "δ": "delta", "τ": "tau", "α": "alpha", "ℓ": "ell",
    "ρ̄": "rhobar", "ρ": "rho", "φ": "phi", "γ": "gamma", "λ": "lambda",
    "μ": "mu", "ν": "nu", "θ": "theta", "κ": "kappa", "ψ": "psi",
    "χ": "chi", "ζ": "zeta", "η": "eta", "ξ": "xi", "ι": "iota",
    "Ā": "Abar", "²": "2", "³": "3", "¹": "1", "×": "x", "∪": "cup",
    "∩": "cap", "−": "-", "→": "to", "∞": "infinity", "≤": "le", "≠": "ne",
}


def canon(s: str) -> str:
    s = re.sub(r"\\(?:mathbb|mathcal)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\text(?:it|bf|sl|rm|sf|tt|normal)\{([^{}]*)\}", r"\1", s)
    s = s.replace("\\infty", "infinity").replace("\\times", "x").replace("\\cdot", "")
    s = s.replace("S̄", "Sbar").replace("s̄", "sbar")
    s = s.replace("α̂", "alphahat")
    s = s.replace("\\v {C}", "C").replace("\\v{C}", "C").replace("\\v{c}", "c")
    s = s.replace('\\"o', "o").replace('\\"u', "u").replace('\\"a', "a")
    s = s.replace("\\'e", "e").replace("\\L", "L").replace("\\l", "l")
    s = s.replace("\\ell", "ell")
    s = s.replace("\\varepsilon", "epsilon").replace("\\varphi", "phi")
    s = re.sub(r"\\(bar|hat|tilde)\{([^{}]*)\}", r"\2\1", s)
    s = re.sub(r"\\(pi|omega|Omega|beta|epsilon|sigma|delta|tau|alpha|rho)", r"\1", s)
    for k, v in GREEK.items():
        s = s.replace(k, v)
    s = s.replace("_{+}", "plus").replace("_+", "plus")
    s = s.replace("{", "").replace("}", "").replace("$", "").replace("^", "").replace("_", "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9]+", "", s).lower()
    return s

