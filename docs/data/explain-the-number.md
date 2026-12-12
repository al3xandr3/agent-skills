## What it does

`explain-the-number` stops an agent from trusting a number before it has ruled out what else the number could be measuring. It applies twice: before a measurement (write down the decision and the result that would change it) and before a result is reported or acted on (a metric movement, model score, A/B lift, forecast, feature importance or benchmark).

It asks for the driver from a breakdown of the actual data, not a story from reading the query, and walks a checklist of usual suspects: leakage, train and serve skew, selection, rows lost in a join, peeking, seasonality, an untuned baseline, a changed metric definition, misaligned time windows, and one big customer driving the total.

## When to reach for it

The agent reaches for it automatically whenever a number will drive a decision. You can also type `/explain-the-number`. Other skills call it too: [technical-writing](../writing/technical-writing.md) and [regression-drivers-report](./regression-drivers-report.md) both use it before reporting a result.

## Common questions

**Where does it come from?**
It is adapted from `principle-explain-the-number` in [cursor/plugins](https://github.com/cursor/plugins) (MIT). The changes, mainly a data-science checklist of confounds, are listed in its `CREDITS.md`.

## It's working if

- Reported numbers come with their sample size, spread and main driver.
- At least one alternative explanation is named and ruled out with evidence before a conclusion.
- The agent says "the effect is inside the noise" when it is.
