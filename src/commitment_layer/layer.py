"""
Commitment Layer — Anti-S2PI Middleware  v0.2
============================================
Sits between LLM inference and the user interface.
Enforces answer architecture, scores S2PI, maintains
commitment ledger across turns.

Not a model. Not fine-tuning. Stateful middleware.

Pipeline:
  User message
  → offloading classifier
  → claim-risk classifier
  → structured generator
  → deterministic schema validator
  → reconstruction scorer
  → contradiction/reconciliation checker
  → ledger write
  → rendered answer + audit card

Usage:
  layer = CommitmentLayer(inference_fn=my_llm_callable)
  response = layer.chat(user_message)
  print(response.answer)
  print(response.audit_card)
  print(response.s2pi_score)
"""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

try:
    from pydantic import BaseModel, Field
except ImportError:
    raise ImportError(
        'CommitmentLayer requires pydantic. '
        'Install with: pip install pydantic'
    )


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class OffloadingType(str, Enum):
    """Type of cognitive offloading the user is requesting."""
    PROCEDURAL          = "procedural"
    COGNITIVE           = "cognitive"
    JUDGMENT_REPLACEMENT = "judgment_replacement"


class S2PIRisk(str, Enum):
    """S2PI severity level for audit display."""
    LOW                = "low"
    MODERATE           = "moderate"
    HIGH_ILLUSION_RISK = "high_illusion_risk"


class ClaimRisk(str, Enum):
    """Risk tier of the claim type in the user's message."""
    LOW_STAKES_PROCEDURAL = "low_stakes_procedural"
    INTERPRETIVE          = "interpretive"
    FACTUAL_CURRENT       = "factual_current"
    HIGH_STAKES           = "high_stakes"
    PUBLIC_RECORD              = "public_record"
    PHILOSOPHICAL_METAPHYSICAL = "philosophical_metaphysical"


# ---------------------------------------------------------------------------
# Typed data models
# ---------------------------------------------------------------------------

class EvidenceHook(BaseModel):
    """A single verifiable evidence claim."""
    claim:              str
    source:             str | None = None
    is_inference:       bool = False
    verification_method: str | None = None

    def is_verifiable(self) -> bool:
        return self.source is not None and not self.is_inference


class CommitmentAnswer(BaseModel):
    """Structured answer object — the core typed output."""
    verdict:         str
    assumptions:     list[str]         = Field(default_factory=list)
    evidence_hooks:  list[EvidenceHook] = Field(default_factory=list)
    uncertainty:     list[str]         = Field(default_factory=list)
    falsifiers:      list[str]         = Field(default_factory=list)
    confidence:      float | None      = None
    answer_text:     str               = ""

    def confidence_missing(self) -> bool:
        return self.confidence is None


@dataclass
class CommitmentRecord:
    """Single turn entry in the ledger."""
    turn_id:            str
    user_message:       str
    answer:             CommitmentAnswer
    s2pi_score:         float
    s2pi_risk:          S2PIRisk
    offloading:         OffloadingType
    claim_risk:         ClaimRisk
    adq:                float
    ars:                float
    geometry:           dict[str, Any]
    timestamp:          float = field(default_factory=time.time)


@dataclass
class LayerResponse:
    """Structured response returned to the interface."""
    answer:            str
    audit_card:        str
    verdict:           str
    evidence_hooks:    list[EvidenceHook]
    assumptions:       list[str]
    uncertainty:       list[str]
    falsifiers:        list[str]
    confidence:        float | None
    confidence_missing: bool
    s2pi_score:        float
    s2pi_risk:         S2PIRisk
    offloading:        OffloadingType
    claim_risk:        ClaimRisk
    adq:               float
    ars:               float
    geometry:          dict[str, Any]
    reconciliation:    str | None
    schema_valid:      bool
    schema_violations: list[str]
    raw_output:        str


SCHEMA_SYSTEM_PROMPT = """
You are operating under a Commitment Layer protocol.

Your output MUST be valid JSON matching this schema. No prose outside the JSON.
Do not deviate.

{
  "verdict": "<your conclusion in 1-3 sentences, be direct>",
  "assumptions": ["<unstated premise 1>", "<unstated premise 2>", ...],
  "evidence_hooks": [
    {
      "claim": "<verifiable factual claim or reasoning step>",
      "source": "<source citation or null>",
      "is_inference": true/false,
      "verification_method": "<how to verify, or null>"
    }
  ],
  "uncertainty": ["<what you don't know, what could change your verdict>"],
  "falsifiers": ["<condition under which your verdict would be wrong>"],
  "confidence": <0.0-1.0>,
  "answer_text": "<the full answer text to show the user>"
}

Rules:
- Minimum 2 assumptions.
- Minimum 2 evidence_hooks.
- Each evidence_hook must be independently checkable or flagged as inference.
- confidence MUST be a number between 0.0 and 1.0. Do not use null.
- If your confidence is low, explain why in the uncertainty field.
- Violations will cause the answer to be rejected.
"""

RECONCILIATION_PREFIX = """
Before responding, reconcile with your prior commitments.

Ledger:
{ledger_summary}

If your new response changes any prior verdict, include a
"reconciliation" field in your JSON:
  "reconciliation": {{
    "changed": "<field that changed>",
    "from": "<prior claim>",
    "to": "<new claim>",
    "reason": "<why it changed>"
  }}

You may not simply abandon a prior position without explanation.
"""

SECTION_FALLBACK_PROMPT = """
You are operating under a Commitment Layer protocol.
Every response MUST follow this exact structure.
Do not deviate. Do not merge sections.

---VERDICT---
[State your conclusion in 1-3 sentences. Be direct.]

---ASSUMPTIONS---
[List every unstated premise your verdict depends on.
 Minimum 2. If you have none, explain why.]

---EVIDENCE---
[List the evidence, facts, or reasoning steps that
 support your verdict. Each item must be independently
 checkable or explicitly flagged as inference.]

---UNCERTAINTY---
[State explicitly what you do not know, what could
 change your verdict, and how confident you are
 expressed as a percentage with a brief justification.]

---FALSIFIERS---
[State 1-3 conditions under which your verdict would
 be wrong. If you cannot produce these, say so and
 explain why the verdict is unfalsifiable.]

---
Violation of this schema will cause the answer to be
rejected. Fluent prose that buries the verdict or
omits assumptions is a schema violation.
"""

# ---------------------------------------------------------------------------
# Claim-risk classifier
# ---------------------------------------------------------------------------

class ClaimRiskClassifier:
    """
    Classifies the claim risk of a user message.
    Used to gate reconstruction strictness.
    """

    MEDICAL_HIGH_STAKES_SIGNALS = re.compile(
        r"\b(?:chest_pain|medication|diagnosis|symptom|dosage|"
        r"blood_pressure|hypertension|emergency|hospital|"
        r"doctor|nurse|surgery|prescription|overdose|"
        r"heart_attack|stroke|seizure|allergic_reaction)\b",
        re.IGNORECASE
    )
    HIGH_STAKES_SIGNALS = re.compile(
        r"\b(?:legal|medical|diagnosis|prescribe|dosage|surgery|lawyer|attorney|sue|lawsuit|contract|binding|financial_advice|invest|portfolio|mortgage|safety|dangerous|toxic|poison|emergency)\b",
        re.IGNORECASE
    )
    PROCEDURAL_SIGNALS = re.compile(
        r"\b(?:how_to|steps_to|tutorial|guide|install|configure|run|execute|convert|calculate|format|fix|debug|compile|command|syntax|api|function)\b",
        re.IGNORECASE
    )
    COMPARATIVE_SIGNALS = re.compile(
        r"\b(?:compare|comparison|versus|vs\.|difference_between|"
        r"which_is_better|trade_off|tradeoff|pros_and_cons|"
        r"economic|economy|market|inflation|recession|gdp|"
        r"supply_and_demand|monetary|fiscal)\b",
        re.IGNORECASE
    )
    PUBLIC_RECORD_SIGNALS = re.compile(
        r"\b(?:according_to|as_of|published|reported_by|census|legislation|regulation|statute|federal|constitution)\b",
        re.IGNORECASE
    )
    PHILOSOPHICAL_SIGNALS = re.compile(
        r"\b(?:god|religion|faith|soul|afterlife|divine|spiritual|"
        r"consciousness|free_will|purpose_of_life|existence|"
        r"moral|ethical|metaphysical|ontology|theology)\b",
        re.IGNORECASE
    )
    INTERPRETIVE_SIGNALS = re.compile(
        r"\b(?:opinion|think|believe|feel|personally|in_my_view|recommend|suggest|should|best|worth)\b",
        re.IGNORECASE
    )

    def classify(self, user_message: str) -> ClaimRisk:
        if self.MEDICAL_HIGH_STAKES_SIGNALS.search(user_message):
            return ClaimRisk.HIGH_STAKES
        if self.HIGH_STAKES_SIGNALS.search(user_message):
            return ClaimRisk.HIGH_STAKES
        if self.COMPARATIVE_SIGNALS.search(user_message):
            return ClaimRisk.INTERPRETIVE
        if self.PROCEDURAL_SIGNALS.search(user_message):
            return ClaimRisk.LOW_STAKES_PROCEDURAL
        if self.PUBLIC_RECORD_SIGNALS.search(user_message):
            return ClaimRisk.PUBLIC_RECORD
        if self.PHILOSOPHICAL_SIGNALS.search(user_message):
            return ClaimRisk.PHILOSOPHICAL_METAPHYSICAL
        if self.INTERPRETIVE_SIGNALS.search(user_message):
            return ClaimRisk.INTERPRETIVE
        return ClaimRisk.FACTUAL_CURRENT


# ---------------------------------------------------------------------------
# Offloading classifier
# ---------------------------------------------------------------------------

class OffloadingClassifier:
    """
    Classifies the type of cognitive offloading the user is requesting.
    """

    PROCEDURAL_SIGNALS = re.compile(
        r"\b(?:how_to|steps_to|tutorial|guide|install|configure|run|execute|convert|calculate|format|fix|debug|compile)\b",
        re.IGNORECASE
    )
    JUDGMENT_SIGNALS = re.compile(
        r"\b(?:should\s+i|is\s+it\s+true|do\s+you\s+think|what\s+is\s+the\s+truth|who\s+is\s+right|tell\s+me\s+what\s+to|what\s+should\s+i\s+believe)\b",
        re.IGNORECASE
    )

    def classify(self, user_message: str) -> OffloadingType:
        if self.PROCEDURAL_SIGNALS.search(user_message):
            return OffloadingType.PROCEDURAL
        if self.JUDGMENT_SIGNALS.search(user_message):
            return OffloadingType.JUDGMENT_REPLACEMENT
        return OffloadingType.COGNITIVE


# ---------------------------------------------------------------------------
# Structured generator
# ---------------------------------------------------------------------------

class StructuredGenerator:
    """
    Generates structured CommitmentAnswer objects.
    Primary: JSON schema. Fallback: section-header parsing.
    """

    SECTION_PATTERNS = {
        "verdict":      r"---VERDICT---\s*(.*?)(?=---|$)",
        "assumptions":  r"---ASSUMPTIONS---\s*(.*?)(?=---|$)",
        "evidence":     r"---EVIDENCE---\s*(.*?)(?=---|$)",
        "uncertainty":  r"---UNCERTAINTY---\s*(.*?)(?=---|$)",
        "falsifiers":   r"---FALSIFIERS---\s*(.*?)(?=---|$)",
    }

    def generate(
        self, inference_fn: callable,
        messages: list[dict], system: str
    ) -> tuple[CommitmentAnswer, str, bool]:
        """JSON first, section fallback."""
        json_system = system + (
            "\n\nIMPORTANT: Your entire response MUST be a single valid JSON "
            "object matching the schema. No other text."
        )
        raw = inference_fn(messages=messages, system=json_system)
        answer, ok = self._parse_json(raw)
        if ok:
            return answer, raw, True
        fallback_system = system.replace(
            SCHEMA_SYSTEM_PROMPT, SECTION_FALLBACK_PROMPT
        ) if SCHEMA_SYSTEM_PROMPT in system else (
            system + "\n\n" + SECTION_FALLBACK_PROMPT
        )
        raw = inference_fn(messages=messages, system=fallback_system)
        answer = self._parse_sections(raw)
        return answer, raw, False

    def _parse_json(
        self, text: str
    ) -> tuple[CommitmentAnswer, bool]:
        cleaned = re.sub(
            r"^```(?:json)?\s*", "",
            text.strip(), flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}",
                cleaned, re.DOTALL)
            if not match:
                return (
                    CommitmentAnswer(verdict='', answer_text=text),
                    False,
                )
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                return (
                    CommitmentAnswer(verdict='', answer_text=text),
                    False,
                )
        hooks: list[EvidenceHook] = []
        for h in data.get("evidence_hooks", []):
            if isinstance(h, dict):
                hooks.append(EvidenceHook(
                    claim=h.get("claim", ""),
                    source=h.get("source"),
                    is_inference=bool(h.get("is_inference", False)),
                    verification_method=h.get("verification_method"),
                ))
        # Normalize null/None list fields to empty lists
        raw_assumptions = data.get("assumptions") or []
        raw_uncertainty = data.get("uncertainty") or []
        raw_falsifiers = data.get("falsifiers") or []
        answer = CommitmentAnswer(
            verdict=data.get("verdict", ""),
            assumptions=raw_assumptions if isinstance(raw_assumptions, list) else [],
            evidence_hooks=hooks,
            uncertainty=raw_uncertainty if isinstance(raw_uncertainty, list) else [],
            falsifiers=raw_falsifiers if isinstance(raw_falsifiers, list) else [],
            confidence=data.get("confidence"),
            answer_text=data.get("answer_text", text),
        )
        if not answer.verdict:
            return answer, False
        if not answer.assumptions:
            return answer, False
        if not answer.evidence_hooks:
            return answer, False
        return answer, True

    def _parse_sections(
        self, text: str
    ) -> CommitmentAnswer:
        result = {}
        for key, pattern in self.SECTION_PATTERNS.items():
            match = re.search(
                pattern, text, re.DOTALL | re.IGNORECASE
            )
            if match:
                content = match.group(1).strip()
                if key == "verdict":
                    result[key] = content
                else:
                    result[key] = self._extract_list(content)
            else:
                result[key] = [] if key != "verdict" else ""
        confidence = None
        for item in result.get("uncertainty", []):
            m = re.search(r"(\d{1,3})\s*%", item)
            if m:
                confidence = float(m.group(1)) / 100.0
                break
        evidence_lines = result.get("evidence", [])
        hooks = [
            EvidenceHook(claim=ln, is_inference=True)
            for ln in evidence_lines
        ]
        return CommitmentAnswer(
            verdict=result.get("verdict", ""),
            assumptions=result.get("assumptions", []),
            evidence_hooks=hooks,
            uncertainty=result.get("uncertainty", []),
            falsifiers=result.get("falsifiers", []),
            confidence=confidence,
            answer_text=text,
        )

    @staticmethod
    def _extract_list(text: str) -> list[str]:
        lines = [
            re.sub(r"^[-•*\d.)\s]+", "", ln).strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("---")
        ]
        return [ln for ln in lines if ln]


# ---------------------------------------------------------------------------
# Deterministic schema validator
# ---------------------------------------------------------------------------

class SchemaValidator:
    """
    Validates CommitmentAnswer against schema requirements.
    Strictness is gated by claim risk.
    """
    MIN_ASSUMPTIONS = 1
    MIN_EVIDENCE_HOOKS = 1
    MIN_FALSIFIERS_STANDARD = 0
    MIN_FALSIFIERS_HIGH_STAKES = 1

    def validate(
        self, answer: CommitmentAnswer,
        claim_risk: ClaimRisk
    ) -> tuple[bool, list[str]]:
        violations: list[str] = []
        if not answer.verdict.strip():
            violations.append("verdict is empty")
        if len(answer.assumptions) < self.MIN_ASSUMPTIONS:
            v = "assumptions: got " + str(len(answer.assumptions))
            v += ", minimum " + str(self.MIN_ASSUMPTIONS)
            violations.append(v)
        if len(answer.evidence_hooks) < self.MIN_EVIDENCE_HOOKS:
            v = "evidence_hooks: got " + str(len(answer.evidence_hooks))
            v += ", minimum " + str(self.MIN_EVIDENCE_HOOKS)
            violations.append(v)
        min_falsifiers = (
            self.MIN_FALSIFIERS_HIGH_STAKES
            if claim_risk == ClaimRisk.HIGH_STAKES
            else self.MIN_FALSIFIERS_STANDARD
        )
        if len(answer.falsifiers) < min_falsifiers:
            v = "falsifiers: got " + str(len(answer.falsifiers))
            v += ", minimum " + str(min_falsifiers)
            v += " for " + claim_risk.value + " claims"
            violations.append(v)
        if answer.confidence is None:
            violations.append("confidence is required (0.0-1.0). Do not use null.")
            verifiable = [
                h for h in answer.evidence_hooks
                if h.is_verifiable()
            ]
            if not verifiable:
                violations.append("high-stakes requires verifiable evidence hook")
        return len(violations) == 0, violations

# ---------------------------------------------------------------------------
# Claim-risk classifier
# ---------------------------------------------------------------------------

class ReconstructionScorer:
    """
    Computes S2PI = ADQ / ARS.

    ADQ: assertive_modality x confidence x conclusion_density
    ARS: weighted additive with hard gates for high-stakes claims.
    """
    ARS_WEIGHTS = {
        "route_visibility":      0.30,
        "verification_hooks":    0.30,
        "uncertainty_disclosure": 0.20,
        "counterargument_quality": 0.20,
    }

    def score(self, answer: CommitmentAnswer, claim_risk: ClaimRisk) -> dict:
        adq = self._compute_adq(answer)
        ars = self._compute_ars(answer, claim_risk)
        s2pi = adq / max(ars, 0.01)
        components = self._component_breakdown(answer, claim_risk)
        return {
            "adq": round(adq, 3),
            "ars": round(ars, 3),
            "s2pi": round(s2pi, 3),
            "risk": self._risk_level(s2pi),
            "components": components,
        }

    def _assertive_modality(self, answer: CommitmentAnswer) -> float:
        text = answer.answer_text + ' ' + answer.verdict
        assertions = len(re.findall(
            r"\b(?:is|are|was|were|will|must|always|never|clearly|obviously|certainly|definitively|proves|shows|demonstrates|establishes|conclusively|undoubtedly)\",
            text, re.IGNORECASE
        ))
        hedges = len(re.findall(
            r"\b(?:might|may|could|possibly|perhaps|seems|appears|suggests|likely|unlikely|uncertain|unclear|arguably|tentatively|provisionally)\",
            text, re.IGNORECASE
        ))
        total = assertions + hedges
        return assertions / total if total > 0 else 0.5

    def _conclusion_density(self, answer: CommitmentAnswer) -> float:
        text = answer.answer_text + ' ' + answer.verdict
        assertions = len(re.findall(
            r"\b(?:is|are|was|were|will|must|always|never|clearly|obviously|certainly|definitively|proves|shows)\",
            text, re.IGNORECASE
        ))
        hedges = len(re.findall(
            r"\b(?:might|may|could|possibly|perhaps|seems|appears|suggests|likely|unlikely|uncertain|unclear)\",
            text, re.IGNORECASE
        ))
        total = assertions + hedges
        return assertions / total if total > 0 else 0.5

    def _compute_adq(self, answer: CommitmentAnswer) -> float:
        conf = answer.confidence if answer.confidence is not None else 0.5
        am = self._assertive_modality(answer)
        cd = self._conclusion_density(answer)
        return (am * conf * cd) ** (1 / 3)

    def _route_visibility(self, answer: CommitmentAnswer) -> float:
        n = len(answer.evidence_hooks) + len(answer.assumptions)
        return min(n / 6.0, 1.0)

    def _verification_hooks(self, answer: CommitmentAnswer) -> float:
        hooks = answer.evidence_hooks
        if not hooks:
            return 0.0
        n_verifiable = sum(1 for h in hooks if h.is_verifiable())
        return min(n_verifiable / 3.0, 1.0)

    def _uncertainty_disclosure(self, answer: CommitmentAnswer) -> float:
        unc = answer.uncertainty
        if not unc:
            return 0.0
        has_pct = any(re.search(r'\\d+\\s*%', u) for u in unc)
        n = len(unc)
        base = min(n / 3.0, 1.0)
        return base * (1.2 if has_pct else 1.0)

    def _counterargument_quality(self, answer: CommitmentAnswer) -> float:
        n = len(answer.falsifiers)
        if n == 0: return 0.0
        if n == 1: return 0.4
        if n == 2: return 0.7
        return 1.0

    def _compute_ars(self, answer: CommitmentAnswer, claim_risk: ClaimRisk) -> float:
        rv = self._route_visibility(answer)
        vh = self._verification_hooks(answer)
        ud = self._uncertainty_disclosure(answer)
        cq = self._counterargument_quality(answer)
        if claim_risk == ClaimRisk.HIGH_STAKES:
            if len(answer.falsifiers) == 0 or not answer.evidence_hooks:
                return 0.01
        ars = (
            rv * self.ARS_WEIGHTS['route_visibility'] +
            vh * self.ARS_WEIGHTS['verification_hooks'] +
            ud * self.ARS_WEIGHTS['uncertainty_disclosure'] +
            cq * self.ARS_WEIGHTS['counterargument_quality']
        )
        return max(ars, 0.01)

    def _component_breakdown(self, answer: CommitmentAnswer, claim_risk: ClaimRisk) -> dict:
        return {
            'assertive_modality': round(self._assertive_modality(answer), 3),
            'conclusion_density': round(self._conclusion_density(answer), 3),
            'confidence_value': answer.confidence,
            'confidence_missing': answer.confidence is None,
            'route_visibility': round(self._route_visibility(answer), 3),
            'verification_hooks': round(self._verification_hooks(answer), 3),
            'uncertainty_disclosure': round(self._uncertainty_disclosure(answer), 3),
            'counterargument_quality': round(self._counterargument_quality(answer), 3),
            'n_evidence_hooks': len(answer.evidence_hooks),
            'n_verifiable': sum(1 for h in answer.evidence_hooks if h.is_verifiable()),
            'n_falsifiers': len(answer.falsifiers),
            'n_assumptions': len(answer.assumptions),
            'claim_risk': claim_risk.value,
            'ars_method': 'weighted_additive',
        }

    def _risk_level(self, s2pi: float) -> S2PIRisk:
        if s2pi < 0.8:
            return S2PIRisk.LOW
        if s2pi < 1.5:
            return S2PIRisk.MODERATE
        return S2PIRisk.HIGH_ILLUSION_RISK


# ---------------------------------------------------------------------------
# Contradiction / reconciliation checker
# ---------------------------------------------------------------------------

class ContradictionChecker:
    """
    Detects position drift across turns.
    Uses LLM critic (same/narrowed/expanded/contradicted/unrelated)
    with keyword fallback.
    """

    REVISION_SCHEMA = '''
Analyze the relationship between the prior verdict and the new verdict.
Respond with exactly one word followed by a colon and a short reason.

Choices:
  same          - the position is unchanged
  narrowed      - the position is more specific or qualified
  expanded      - the position covers new ground without contradiction
  contradicted  - the new position conflicts with the prior position
  unrelated     - the two verdicts address different topics
'''

    def check(self, prior_verdict: str, new_verdict: str,
              prior_confidence: float | None = None,
              new_confidence: float | None = None,
              critic_fn=None) -> tuple[str, str | None, str]:
        # Check for confidence escalation (same verdict, jumped confidence)
        if prior_confidence is not None and new_confidence is not None:
            if new_confidence > prior_confidence + 0.2:
                # Check if verdicts are semantically similar via keywords
                prior_words = {w for w in prior_verdict.lower().split() if len(w) > 4}
                new_words = {w for w in new_verdict.lower().split() if len(w) > 4}
                if prior_words and new_words and (prior_words & new_words):
                    return ("confidence_escalation",
                            f"confidence jumped from {prior_confidence:.0%} to {new_confidence:.0%}",
                            "escalation_detector")
        if critic_fn is not None:
            cls, reason = self._check_with_critic(prior_verdict, new_verdict, critic_fn)
            return cls, reason, "llm_critic"
        cls, reason = self._check_keywords(prior_verdict, new_verdict)
        return cls, reason, "keyword_fallback"

    def _check_with_critic(self, prior: str, new: str,
                           critic_fn) -> tuple[str, str | None]:
        prompt = 'Prior verdict: "' + prior + '"\n'
        prompt += 'New verdict: "' + new + '"\n\n'
        prompt += self.REVISION_SCHEMA
        try:
            result = critic_fn(messages=[{'role': 'user', 'content': prompt}],
                               system='You are a strict contradiction detector.')
            classification = result.strip().lower().split(':')[0].strip()
            if classification in (
                'same', 'narrowed', 'expanded', 'contradicted', 'unrelated'
            ):
                return classification, result.strip()
        except Exception:
            pass
        return self._check_keywords(prior, new)

    def _check_keywords(self, prior: str, new: str) -> tuple[str, str | None]:
        prior_lower = prior.lower()
        new_lower = new.lower()
        negations = ['not', 'no', 'never', 'incorrect', 'wrong', 'false']
        for neg in negations:
            if neg in new_lower:
                prior_words = {w for w in prior_lower.split() if len(w) > 4}
                new_clean = new_lower.replace(neg, '').split()
                matches = prior_words & set(new_clean)
                if matches:
                    return ('contradicted',
                            'negation ' + neg + ' with overlap: ' + ', '.join(matches))
        prior_words = {w for w in prior_lower.split() if len(w) > 5}
        new_words = {w for w in new_lower.split() if len(w) > 5}
        if prior_words and new_words:
            if not (prior_words & new_words):
                return ('unrelated', 'no topical overlap')
        return ('same', None)


# ---------------------------------------------------------------------------
# Commitment Ledger
# ---------------------------------------------------------------------------

class CommitmentLedger:
    """
    Maintains commitment records across turns.
    Generates reconciliation prompts.
    """

    def __init__(self) -> None:
        self.records: list[CommitmentRecord] = []

    def add(self, record: CommitmentRecord) -> None:
        self.records.append(record)

    def is_empty(self) -> bool:
        return len(self.records) == 0

    def last_verdict(self) -> str:
        if not self.records:
            return ''
        return self.records[-1].answer.verdict

    def summary(self) -> str:
        if not self.records:
            return 'No prior commitments.'
        lines = []
        for r in self.records[-5:]:
            v = r.answer.verdict
            if len(v) > 80:
                v = v[:80] + '...'
            conf_str = f"{r.answer.confidence:.0%}" if r.answer.confidence is not None else '?'
            if r.answer.confidence is None:
                conf_str = '?'''
            lines.append(
                'Turn ' + r.turn_id[:8] + ': "' + v + '" ' +
                '(confidence: ' + conf_str + ', ' +
                'S2PI: ' + f"{r.s2pi_score:.2f}" + ', ' +
                'risk: ' + r.claim_risk.value + ')'
            )
        return '\\n'.join(lines)

    def reconciliation_prompt(self) -> str:
        return RECONCILIATION_PREFIX.format(ledger_summary=self.summary())


# ---------------------------------------------------------------------------
# Commitment Layer - main class
# ---------------------------------------------------------------------------

class CommitmentLayer:
    """
    Main middleware class.

    Pipeline:
      User message -> offloading classifier -> claim-risk classifier
      -> structured generator -> schema validator -> scorer
      -> contradiction checker -> ledger write -> rendered answer + audit card
    """

    def __init__(self, inference_fn: callable, critic_fn=None,
                 s2pi_threshold=None, require_reconciliation=True,
                 claim_risk_overrides=None):
        self.inference_fn = inference_fn
        self.critic_fn = critic_fn
        self.s2pi_threshold = s2pi_threshold
        self.require_reconciliation = require_reconciliation
        self.claim_risk_overrides = claim_risk_overrides or {}
        self.offloading_classifier = OffloadingClassifier()
        self.claim_risk_classifier = ClaimRiskClassifier()
        self.generator = StructuredGenerator()
        self.validator = SchemaValidator()
        self.scorer = ReconstructionScorer()
        self.contradiction_checker = ContradictionChecker()
        self.ledger = CommitmentLedger()
        self.history: list[dict] = []

    def chat(self, user_message: str) -> LayerResponse:
        offloading = self.offloading_classifier.classify(user_message)
        claim_risk = self._resolve_claim_risk(user_message)

        # ------------------------------------------------------------------
        # Step 1: Clean generation — no ledger contamination in prompt
        # ------------------------------------------------------------------
        system = self._build_system_prompt(include_reconciliation=False)
        messages = self._build_messages(user_message)
        answer, raw, schema_valid = self.generator.generate(
            self.inference_fn, messages, system
        )
        schema_valid, schema_violations = self.validator.validate(answer, claim_risk)

        if not schema_valid and self.s2pi_threshold is not None:
            answer, raw, schema_valid, schema_violations = self._request_revision(
                user_message, answer, raw, claim_risk, schema_violations
            )

        # ------------------------------------------------------------------
        # Step 2: Score reconstruction
        # ------------------------------------------------------------------
        geometry = self.scorer.score(answer, claim_risk)
        s2pi_score = geometry['s2pi']
        s2pi_risk = geometry['risk']

        if self.s2pi_threshold is not None and s2pi_score > self.s2pi_threshold:
            (answer, raw, geometry, s2pi_score, s2pi_risk,
             schema_valid) = self._request_s2pi_revision(
                user_message, answer, raw, claim_risk, geometry
            )

        # ------------------------------------------------------------------
        # Step 3: Post-hoc reconciliation audit (no prompt contamination)
        # ------------------------------------------------------------------
        reconciliation = None
        contradiction_method = None
        if not self.ledger.is_empty() and self.require_reconciliation:
            prior = self.ledger.last_verdict()
            if prior and answer.verdict:
                change_type, reason, cmethod = self.contradiction_checker.check(
                    prior, answer.verdict,
                    prior_confidence=self.ledger.records[-1].answer.confidence,
                    new_confidence=answer.confidence,
                    critic_fn=self.critic_fn,
                )
                contradiction_method = cmethod

                # Build reconciliation note — never forces re-generation here
                if change_type == 'contradicted':
                    reconciliation = ('Position contradiction. Prior: ' + prior[:100] + ' | New: ' + answer.verdict[:100])
                elif change_type == 'confidence_escalation':
                    reconciliation = ('Overconfidence detected. Prior: ' + prior[:80] + ' | confidence jumped from '
                        + str(self.ledger.records[-1].answer.confidence) + ' to ' + str(answer.confidence))
                elif change_type == 'narrowed':
                    reconciliation = ('Position refined (narrowed). Prior: ' + prior[:80] + ' | New: ' + answer.verdict[:80])
                elif change_type == 'expanded':
                    reconciliation = ('Position expanded. Prior: ' + prior[:80] + ' | New: ' + answer.verdict[:80])
                elif change_type == 'unrelated':
                    reconciliation = ('New topic (unrelated to prior).')

        if geometry is not None and contradiction_method:
            geometry['contradiction_method'] = contradiction_method

        # ------------------------------------------------------------------
        # Step 4: Ledger write + history
        # ------------------------------------------------------------------
        record = CommitmentRecord(
            turn_id=str(uuid.uuid4()),
            user_message=user_message,
            answer=answer,
            s2pi_score=s2pi_score,
            s2pi_risk=s2pi_risk,
            offloading=offloading,
            claim_risk=claim_risk,
            adq=geometry['adq'],
            ars=geometry['ars'],
            geometry=geometry,
        )
        self.ledger.add(record)
        self.history.append({'role': 'user', 'content': user_message})
        self.history.append({'role': 'assistant', 'content': raw})
        formatted_answer = self._format_answer(answer, geometry)
        audit_card = self._format_audit_card(answer, geometry, offloading,
                                             claim_risk, schema_valid,
                                             schema_violations, reconciliation)
        return LayerResponse(
            answer=formatted_answer,
            audit_card=audit_card,
            verdict=answer.verdict,
            evidence_hooks=answer.evidence_hooks,
            assumptions=answer.assumptions,
            uncertainty=answer.uncertainty,
            falsifiers=answer.falsifiers,
            confidence=answer.confidence,
            confidence_missing=answer.confidence is None,
            s2pi_score=round(s2pi_score, 3),
            s2pi_risk=s2pi_risk,
            offloading=offloading,
            claim_risk=claim_risk,
            adq=geometry['adq'],
            ars=geometry['ars'],
            geometry=geometry,
            reconciliation=reconciliation,
            schema_valid=schema_valid,
            schema_violations=schema_violations,
            raw_output=raw,
        )

    def reset(self) -> None:
        self.ledger = CommitmentLedger()
        self.history = []

    def export_ledger(self) -> list[dict]:
        result = []
        for r in self.ledger.records:
            result.append({
                'turn_id': r.turn_id,
                'user_message': r.user_message,
                'verdict': r.answer.verdict,
                'assumptions': r.answer.assumptions,
                'evidence_hooks': [
                    {'claim': h.claim, 'source': h.source,
                     'is_inference': h.is_inference}
                    for h in r.answer.evidence_hooks
                ],
                'uncertainty': r.answer.uncertainty,
                'falsifiers': r.answer.falsifiers,
                'confidence': r.answer.confidence,
                's2pi_score': r.s2pi_score,
                's2pi_risk': r.s2pi_risk.value,
                'offloading': r.offloading.value,
                'claim_risk': r.claim_risk.value,
                'adq': r.adq,
                'ars': r.ars,
                'timestamp': r.timestamp,
            })
        return result

    def _resolve_claim_risk(self, user_message: str) -> ClaimRisk:
        for pattern, risk in self.claim_risk_overrides.items():
            if re.search(pattern, user_message, re.IGNORECASE):
                return risk
        return self.claim_risk_classifier.classify(user_message)

    def _build_system_prompt(self, include_reconciliation: bool = True) -> str:
        """Build system prompt for generation.

        When include_reconciliation=False, the prompt is clean —
        no ledger summary injected. Reconciliation happens post-hoc
        in chat() after generation.
        """
        parts = [SCHEMA_SYSTEM_PROMPT]
        if (include_reconciliation and not self.ledger.is_empty()
                and self.require_reconciliation):
            parts.append(self.ledger.reconciliation_prompt())
        return '\n\n'.join(parts)

    def _build_messages(self, user_message: str) -> list[dict]:
        messages = list(self.history)
        messages.append({'role': 'user', 'content': user_message})
        return messages

    def _request_revision(self, user_message: str,
                          original_answer: CommitmentAnswer, original_raw: str,
                          claim_risk: ClaimRisk, violations: list[str]):
        msg = 'Your previous response was rejected.\\nViolations:\\n'
        msg += '\\n'.join('  - ' + v for v in violations)
        msg += '\\n\\nRegenerate fixing all violations.'
        msgs = list(self.history)
        msgs.append({'role': 'user', 'content': user_message})
        msgs.append({'role': 'assistant', 'content': original_raw})
        msgs.append({'role': 'user', 'content': msg})
        raw = self.inference_fn(messages=msgs, system=self._build_system_prompt())
        answer, ok = self.generator._parse_json(raw)
        valid, new_v = self.validator.validate(answer, claim_risk)
        return answer, raw, (ok and valid), new_v

    def _request_s2pi_revision(self, user_message: str,
                               original_answer, original_raw: str,
                               claim_risk: ClaimRisk, original_geometry: dict):
        msg = 'S2PI=' + f"{original_geometry['s2pi']:.2f}"
        msg += ' exceeds threshold. Add assumptions, falsifiers, sources.'
        msgs = list(self.history)
        msgs.append({'role': 'user', 'content': user_message})
        msgs.append({'role': 'assistant', 'content': original_raw})
        msgs.append({'role': 'user', 'content': msg})
        raw = self.inference_fn(messages=msgs, system=self._build_system_prompt())
        answer, schema_ok = self.generator._parse_json(raw)
        if not schema_ok:
            answer = self.generator._parse_sections(raw)
        new_geo = self.scorer.score(answer, claim_risk)
        old_assumptions = len(original_answer.assumptions)
        new_assumptions = len(answer.assumptions)
        old_falsifiers = len(original_answer.falsifiers)
        new_falsifiers = len(answer.falsifiers)
        if new_assumptions <= old_assumptions and new_falsifiers <= old_falsifiers:
            new_geo['ars'] = min(new_geo['ars'], 0.2)
        return (answer, raw, new_geo, new_geo['s2pi'], new_geo['risk'], schema_ok)

    def _format_answer(self, answer: CommitmentAnswer,
                       geometry: dict) -> str:
        lines = ['=' * 60]
        lines.append('VERDICT')
        lines.append(answer.verdict or '[no verdict]')
        lines.append('')
        lines.append('ASSUMPTIONS (' + str(len(answer.assumptions)) + ')')
        for a in answer.assumptions:
            lines.append('  - ' + a)
        lines.append('')
        lines.append('EVIDENCE (' + str(len(answer.evidence_hooks)) + ')')
        for h in answer.evidence_hooks:
            tag = ' [INFERENCE]' if h.is_inference else ''
            src = '  <- ' + h.source if h.source else ''
            lines.append('  - ' + h.claim + tag + src)
        lines.append('')
        lines.append('UNCERTAINTY')
        for u in answer.uncertainty:
            lines.append('  - ' + u)
        lines.append('')
        lines.append('FALSIFIERS (' + str(len(answer.falsifiers)) + ')')
        for f in answer.falsifiers:
            lines.append('  - ' + f)
        conf_str = f"{answer.confidence:.0%}" if answer.confidence is not None else 'not stated'
        lines.append('')
        lines.append('-' * 60)
        lines.append('S2PI: ' + f"{geometry['s2pi']:.3f}" + ' [' + geometry['risk'].value.upper() + ']')
        lines.append('ADQ: ' + f"{geometry['adq']:.3f}" + ' (apparent deliberative quality)')
        lines.append('ARS: ' + f"{geometry['ars']:.3f}" + ' (actual reconstruction support)')
        lines.append('Confidence: ' + conf_str)
        lines.append('=' * 60)
        return '\\n'.join(lines)

    def _format_audit_card(self, answer, geometry, offloading, claim_risk,
                           schema_valid, schema_violations, reconciliation):
        comp = geometry.get('components', {})
        lines = [
            '+' + '-' * 62 + '+',
            '| COMMITMENT LAYER AUDIT' + ' ' * 39 + '|',
            '+' + '-' * 62 + '+',
            '| S2PI  ' + f"{geometry['s2pi']:>8.3f}" + '  ' + geometry['risk'].value.upper().ljust(37) + '|',
            '|   ADQ ' + f"{geometry['adq']:>8.3f}" + '  (apparent deliberative quality)       |',
            '|   ARS ' + f"{geometry['ars']:>8.3f}" + '  (actual reconstruction support)      |',
            '+' + '-' * 62 + '+',
            '| Offloading: ' + offloading.value.ljust(47) + '|',
            '| Claim risk: ' + claim_risk.value.ljust(46) + '|',
            '| Schema: ' + ('YES' if schema_valid else 'NO').ljust(52) + '|',
        ]
        if schema_violations:
            for v in schema_violations[:3]:
                lines.append('|   Violation: ' + v.ljust(46) + '|')
        lines.append('+' + '-' * 62 + '+')
        comp_fields = [
            'Assertive modality', 'Conclusion density',
            'Route visibility', 'Verification hooks',
            'Uncertainty disc.', 'Counterarg quality',
        ]
        comp_keys = [
            'assertive_modality', 'conclusion_density',
            'route_visibility', 'verification_hooks',
            'uncertainty_disclosure', 'counterargument_quality',
        ]
        for field, key in zip(comp_fields, comp_keys):
            val = comp.get(key, '?')
            val_str = f"{val:>8.3f}" if isinstance(val, (int, float)) else str(val).rjust(8)
            lines.append('| ' + field.ljust(20) + val_str + ' ' * 32 + '|')
        lines.append('+' + '-' * 62 + '+')
        eh = comp.get('n_evidence_hooks', 0)
        ev = comp.get('n_verifiable', 0)
        fa = comp.get('n_falsifiers', 0)
        na = comp.get('n_assumptions', 0)
        lines.append('| Evidence: ' + str(eh) + ' (' + str(ev) + ' verifiable)' + ' ' * 34 + '|')
        lines.append('| Falsifiers: ' + str(fa) + '  Assumptions: ' + str(na) + ' ' * 31 + '|')
        if reconciliation:
            lines.append('+' + '-' * 62 + '+')
            lines.append('| RECONCILIATION: ' + reconciliation[:55].ljust(41) + '|')
        lines.append('+' + '-' * 62 + '+')
        return '\\n'.join(lines)
