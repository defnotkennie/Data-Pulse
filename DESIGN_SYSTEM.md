# DataPulse design system

## Layout

Use a light, single-page Streamlit dashboard with a file and rule configuration panel followed by overview, column profile, validation failures, and Kenny's summary. Use Streamlit's native controls and tables.

## Visual tokens

| Token | Value | Use |
| --- | --- | --- |
| Canvas | `#F7F9FC` | Page background |
| Surface | `#FFFFFF` | Panels and tables |
| Text | `#18243A` | Headings and body text |
| Accent | `#2459C5` | Primary action and focus |

Use system sans-serif for the interface. Use short sentence-case labels. Pair status colors with clear text and identify empty, success, and error states in words.

## Data and copy

- Lead with rows checked, affected rows, and rule failures. Show the eligible denominator with rates.
- Place the failure filter directly above the affected-record table. Keep original values legible and show when the preview is capped.
- Put Kenny's joke first in the remediation panel, followed by the issue summary and actionable fixes. Show whether Ollama or local templates selected the advice. Keep the Spark metrics visible on their own.
- Use brief, actionable input errors. Avoid decorative labels, filler text, stock imagery, and placeholder metrics.
