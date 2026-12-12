---
name: explain-the-number
description: "Apply before you design or run a measurement whose result will drive a decision, and before you report, trust, or act on a number: a metric movement, model score, A/B lift, forecast, feature importance, benchmark, or eval result. Rules out that the number measures something other than what you think."
license: MIT
---

# Explain the number

- **Write the decision before you run.** Name the result that would change it, and the noise floor. Build an interval for the effect from the run-to-run or period-to-period spread. If that interval crosses the threshold that would change the decision, the result is inconclusive: say so, do not act on it.
- **Name what drives the result.** Say which segment, population, feature, or period produces the number, from a breakdown of the actual data. A story from reading the query is not a driver.
- **List what else the number could be measuring, and rule out each with evidence.** Check at least:
  - Leakage: a feature, filter, or label that uses information from after the prediction time.
  - Train and serve skew, or offline and online skew.
  - Selection or survivorship: who entered the data and who dropped out.
  - Rows lost or duplicated by a join or filter. Compare row counts before and after each step.
  - Multiple comparisons, or peeking at an experiment before its planned end.
  - Novelty, seasonality, holidays, or a partial period.
  - A baseline that was not tuned, or not measured the same way.
  - A changed metric definition, a logging change, or a backfill.
  - Misaligned time windows, timezones, or calendars.
  - One large customer or a tiny segment driving the total.
- **Keep the sample size, the spread or interval, and the main driver next to the number** wherever you report it.

For a model or eval result, also check that every run completed the task, that the gap holds across seeds, folds, and time splits, and that the scenario matters to the decision.
