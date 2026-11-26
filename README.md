# Save Vasco

Codename: **Silky Phoenix**

An app that estimates an insulin dose from food *and* lifestyle factors (sleep, illness, exercise,
stress), and explains its reasoning in natural language.

> ⚠️ **Safety:** This is a decision-support prototype, not a medical device. Any dose it suggests
> must be checked by the user and their care team before it is acted on.

## Problem

Insulin needs depend on more than food. Sleep, exercise, stress and illness all shift them, and
most calculators ignore those factors.

## Inputs

**Per estimate (minimal):**
- Carbs (g)
- Sugar (g)
- Illness / flu (y/n)
- Sleep (hours)

**Profile (permanent):**
- Height, weight, age
- Diabetes type
- Last insulin dose: date/time and amount
- Comorbidities

## Output

A recommended insulin dose **range**, with a plain-language explanation of how the inputs led to it.

## MVP

1. The user enters the inputs (natural language is fine).
2. The model estimates a dose range and explains it.

## Open questions

- [ ] Tech stack (mobile, web, or chat-based?)
- [ ] Estimation approach: rule-based formula (carb ratio + correction factor) with lifestyle
      adjustments, an LLM, or both
- [ ] Where profile and dose history are stored, and how it is kept private
- [ ] Exercise and stress inputs: in the MVP or later?
