# T1024 · English Report Five Dimensions

This package extends the deterministic English report work beyond the signed
Stability pilot. It generates Communication, Emotion, Values, Pace, and
Expression from the same 13 x 13 relationship fixture used by T1023.

## Generate

The chart engine needs the system Python installation with `ephem`:

```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" `
  -X utf8 "tools/透视镜qa/build_en_five_dims.py" `
  --out "server/rules/T1024-EN六维/_产出"
```

## Rule mapping

- Communication uses the seven signed rules in the `沟通` group.
- Expression uses the same seven signed rules from `沟通`. The output function
  is separate: Communication reads shared ground and conversational reception;
  Expression reads voice, wording, credibility, and sharpness.
- Emotion uses the seven signed rules in the `安全感` group.
- Values and Pace do not load a rule group. Their reports contain chart facts
  only and explicitly state that no signed rule exists for the dimension.

Every hit in Communication, Expression, or Emotion appears as its own paragraph
with a `Source:` line. The line names the edition, work, and chapter; it does not
contain a rule identifier. Advice always sits under `Try this` and is not
presented as a classical conclusion.

## Output contract

The generator processes 13 men x 13 women = 169 pairs for each dimension, for
845 reports total. It asserts before writing:

- 169 pairs per dimension;
- 169 unique full texts per dimension;
- 120-350 English words per report, counted with `[A-Za-z']+`;
- no rule identifier in report prose;
- no whole-word `always`, `never`, `destined`, or `guaranteed`;
- one `Source:` line for every signed-rule hit;
- no `Source:` line in Values or Pace.

`_产出/stats.json` uses the same per-dimension fields as T1023. Each dimension
stores three reports under its own directory. Sample selection is deterministic:
signed dimensions cover distinct signal tiers, while Values and Pace use the
minimum, median, and maximum chart-contrast fixtures.

No `server/app` engine, T1021 signed rule, T1023 pilot, or online page is
modified by this package.
