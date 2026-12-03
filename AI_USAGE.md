# AI usage
Antigravity to explain the task and review the code
Keep all three headings exactly as they are. If this file is missing or any heading is
missing, the grader stops and gives 0 ("AI_USAGE.md missing or incomplete"). The content
is not scored, but your Track Mentor reads it and the W8 defence can ask about it.

## Tools
Antigravity
<!-- Which tools you used (ChatGPT, Copilot, Claude, Cursor, none...) and for which parts. -->

## What AI got wrong
it was suggesting for me to run .venv\Scripts\activate but my power shell cant run scripts it is blocked so i didnt do that suggestion and ran through the interpreter directly 
<!-- At least one thing an assistant got wrong that you changed, and how you noticed
(a test failed, the docs said otherwise, you ran it). -->

## In my own words

<!-- Answer without AI, one or two sentences each. -->

1. A worker finishes OCR, writes the result, then crashes before calling `complete`. What happens next, and why must the job be idempotent?
another worker takes the job and runs the ocr again and it has to be idempotent so the job give the same answer in both tiimes with no duplication because the the queue only garantees at least once

2. Why is `route` labelled with the template and not the real path?
if it was labelled withe the real path then every jo would create a new time series and the cardinality explosion would use most of the memory and makes the metric useless for grouping unlike the template label it keeps 1 sereis per endpoint