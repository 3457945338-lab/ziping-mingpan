# Long form — Medium / Substack / Dev.to

Use this one article on all three. Each platform can have its own short intro, but keep the body and links the same.

## Title

```text
What a Four Pillars chart can — and cannot — tell you
```

## Body

```text
A Four Pillars (Bazi) chart is built from a birth date, a birth time and a birthplace. Those inputs are turned into four pillars — year, month, day and hour — and each pillar has a stem above and a branch below. Four pillars, two characters each: eight characters in total.

That is the chart. Everything else is interpretation.

I think this distinction matters. Many Bazi readings mix observations you can check on the chart with broad claims about a person's future, and both are presented in the same confident voice. A reader should be able to tell them apart.

## Why the birth data is not optional

A real chart needs a date, a time and a place. The time decides the hour pillar; the place feeds the solar-time and timezone calculation. A fixed teaching sample is useful for learning, but it is not someone's chart.

Ziping Mingpan requires those inputs for a real report. The home page's sample is explicitly fixed for learning, not a way to get a personal reading without birth information.

## What can be checked on the chart

Some statements are direct facts. In Jia Zi, the Day Pillar is Jia Zi. The top character of the Day Pillar is the Day Master, so the Day Master is Jia. The branch is Zi.

The four pillars give eight characters: four stems and four branches. Hidden stems are supporting details that sit inside the branches; they are not extra characters in the eight-character count.

These are useful because they are stable. You can look at them, check them, and use them as the ground for the next step.

## Where interpretation begins

"Jia is your Day Master" is a chart fact. "You will be successful" is a claim about the future. The second statement needs much more: a rule, the conditions under which the rule applies, and ideally a source that can be checked.

A single Day Pillar is not enough to predict whether someone will succeed or fail. If a reading jumps from one character to a life outcome without explaining the path, that is a warning sign. Ask what the claim is based on. If the answer is only the tone of the reading, the claim is not yet evidence.

## Why open source

I open-sourced Ziping Mingpan because a system that asks people to trust its reasoning should be inspectable.

The public repository includes the runtime code, the report logic and a corpus of 4,732 classical passages with 405 citation cards. The license is MIT. The live app UI is currently Chinese, and the README is in English; the goal is to make the chart facts, the rules and the cited sources visible rather than hiding them behind a single score or a personality paragraph.

This is a traditional-culture learning tool, not a scientific prediction engine. It is not medical, legal or financial advice, and it does not promise that a reading will come true. The point of showing evidence is to make the limits and the reasoning easier to examine, not to make the claims sound more certain.

## How to use it

If you want to look at a sample chart, open the site. If you want to read the code or follow the project, the English README is on GitHub. If you have feedback on the evidence cards, terminology or citations, Issues and Discussions are open.

- Live app: https://ziping.twocharts.app/
- GitHub (English README): https://github.com/3457945338-lab/ziping-mingpan

A chart can be a structured way to think about a person's life. It cannot, by itself, tell us the future. Keeping those two ideas separate is the most useful thing this project can offer.
```

## Medium

- Title: `What a Four Pillars chart can — and cannot — tell you`
- Subtitle: `A chart is data. An interpretation is a claim.`
- Tags: `Bazi`, `Chinese Culture`, `Open Source`, `Data Provenance`
- Add canonical link to the GitHub repo if available.

## Substack

- Subject line: `A Bazi chart is not a prophecy`
- Preview text: `What a Four Pillars chart can — and cannot — tell you.`
- Add a link to the GitHub README at the end.

## Dev.to

- Title: `What a Four Pillars chart can — and cannot — tell you`
- Tags: `opensource`, `python`, `dataviz`, `culture`
- Add a short technical note at the bottom:

```text
Technical note: Ziping Mingpan is MIT-licensed. The public repo contains the runtime code, server-side report logic, the five core classical corpus files, deployment templates and an English README. It separates chart facts, rules and citation cards, which makes it possible to inspect why a statement is in a report.
```

- Use the same English cards as the cover image.
