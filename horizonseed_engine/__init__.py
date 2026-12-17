"""HorizonSeed engine: commitments vs machinery, evidence first.

Two extraction paths: the offline demo (deterministic sentence selector,
acceptance by construction, not a model result) and saved pilot records
(records.analyse_from_records; the pilot rev1 HAS run -- M0 93.94%,
G3 6.06% FAIL >5%, G4 1.04%, G5 98.33% 59/60, cap 120/200 after rev1, cumulative 180/200, records not
local). Pairing is heuristic in both. See ENGINE_README.md limitations
before citing anything.
"""
__version__ = "0.1.0"  # demo; not a validated release

from .pipeline import analyse, analyse_documents
from .records import analyse_from_records, classify_unsupported
from .validator import validate_occurrence, g4_union
from .feasibility import production_ceiling

__all__ = ["analyse", "analyse_documents", "analyse_from_records",
           "classify_unsupported", "validate_occurrence",
           "g4_union", "production_ceiling", "__version__"]
