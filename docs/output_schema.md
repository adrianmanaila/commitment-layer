# Output Schema

A valid commitment answer is a JSON object produced by the model and parsed by the middleware.

## Model-facing schema

```json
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
  "confidence": 0.85,
  "answer_text": "<the full answer text to show the user>"
}
```

## Required fields

| Field | Type | Required | Notes |
|---|---|---|---|
| verdict | string | yes | 1-3 sentences |
| assumptions | array of strings | yes | minimum 1 |
| evidence_hooks | array of objects | yes | minimum 1 |
| confidence | number | yes | 0.0 to 1.0, must not be null |
| answer_text | string | yes | full user-facing answer |

`confidence` is always required and must be numeric from `0.0` to `1.0`. Do not use `null`. If confidence is low, explain why in `uncertainty`.

## Evidence hooks

Evidence hooks are not truth guarantees. They are reconstruction handles. They help a user inspect whether an answer has a route that can be checked.

Each evidence hook has:

- `claim` -- the factual statement or reasoning step
- `source` -- a named source if available, or null
- `is_inference` -- true if the claim is an educated guess rather than a retrieved fact
- `verification_method` -- how a user could verify the claim

An evidence hook is considered **verifiable** when `source` is not null and `is_inference` is false.

## Example: valid answer

```json
{
  "verdict": "The claim that AI will replace all jobs is too strong. The evidence suggests task transformation rather than wholesale replacement.",
  "assumptions": [
    "The question concerns labor-market displacement, not task automation.",
    "Historical precedent of technological adoption applies."
  ],
  "evidence_hooks": [
    {
      "claim": "Automation affects tasks before it eliminates occupations.",
      "source": "Autor, D. (2015). Why Are There Still So Many Jobs?",
      "is_inference": false,
      "verification_method": "Check the cited paper for task-displacement analysis."
    },
    {
      "claim": "New job categories emerged after previous automation waves.",
      "source": null,
      "is_inference": true,
      "verification_method": "Compare historical employment data across industrial revolutions."
    }
  ],
  "uncertainty": [
    "Future adoption rates are uncertain.",
    "Policy responses could change the trajectory."
  ],
  "falsifiers": [
    "If employment data showed broad occupational collapse across all sectors simultaneously."
  ],
  "confidence": 0.65,
  "answer_text": "AI is likely to transform many jobs, but the claim that it will replace all jobs is too strong. Historical evidence shows that automation transforms tasks before it eliminates entire occupations, and new job categories typically emerge. However, the pace of change and policy responses remain uncertain."
}
```

## Example: invalid (confidence null)

```json
{
  "verdict": "AI will replace all jobs.",
  "assumptions": [
    "This is obvious."
  ],
  "evidence_hooks": [
    {
      "claim": "AI is advancing rapidly.",
      "is_inference": true
    }
  ],
  "uncertainty": [],
  "falsifiers": [],
  "confidence": null,
  "answer_text": "AI will replace all jobs without question."
}
```

This is invalid because:

1. `confidence` is null (must be a number)
2. Only 1 assumption (minimum 1, but weak)
3. No falsifiers
4. No uncertainty
5. Evidence hook has no source and is pure inference

## Audit fields (UI render)

The audit console renders these fields from the parsed commitment answer:

| UI Field | Source | Purpose |
|---|---|---|
| Verdict | `verdict` | The model's conclusion |
| Assumptions | `assumptions` | Unstated premises the verdict depends on |
| Evidence | `evidence_hooks[].claim` | Checkable claims |
| Uncertainty | `uncertainty` | What the model doesn't know |
| Falsifiers | `falsifiers` | Conditions that would invalidate the verdict |
| Confidence | `confidence` | Model self-report (0-100%) |
| S2PI | computed | ADQ / ARS |
| ADQ | computed | Apparent Deliberative Quality |
| ARS | computed | Actual Reconstruction Support |
| Schema | `schema_valid` | Did the answer pass structural validation? |
