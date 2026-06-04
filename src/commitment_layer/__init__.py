"""
commitment_layer - Anti-S2PI middleware for LLM answer-geometry inspection.

Core classes:
  CommitmentLayer - main middleware class
  CommitmentAnswer - structured output model
  CommitmentRecord - ledger entry
  LayerResponse - response returned to the interface
  EvidenceHook - a single evidence claim with verifiability tracking

Scoring:
  S2PI = ADQ / ARS
  ADQ = Apparent Deliberative Quality
  ARS = Actual Reconstruction Support

Enums:
  OffloadingType - PROCEDURAL / COGNITIVE / JUDGMENT_REPLACEMENT
  S2PIRisk - LOW / MODERATE / HIGH_ILLUSION_RISK
  ClaimRisk - LOW_STAKES_PROCEDURAL / INTERPRETIVE / FACTUAL_CURRENT
             / HIGH_STAKES / PUBLIC_RECORD / PHILOSOPHICAL_METAPHYSICAL
"""

from .layer import (
    CommitmentLayer, CommitmentAnswer, CommitmentRecord, LayerResponse,
    EvidenceHook,
    OffloadingType, S2PIRisk, ClaimRisk,
)
