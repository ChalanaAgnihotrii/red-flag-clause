# postcheck

Checks a finished post before it goes live. Plain code reads the caption, so no model is needed and the same post always gets the same answer.

```python
from postcheck.caption import Brief, Post, check

brief = Brief(brand="Example Glow Skincare", hashtags=["#GlowWithExample"], mentions=["@exampleglow"])
post = Post(caption="Glow day with @exampleglow #GlowWithExampel #ad", ai_uses=["routine_edit"])
for problem in check(post, brief):
    print(problem.level, "-", problem.message)
```

| It checks | How |
|---|---|
| Ad label | On ASCI's list, near the start, not at the end and not buried in hashtags |
| Label on a video with no caption | Shown for long enough |
| Hashtags and mentions | Exact match with the brief; points out likely spelling mistakes |
| Publishing date | Inside the brief's dates |
| AI use | The creator says what AI was used, and the rules say if it needs a label or is not allowed |

`fix` means the post breaks a rule or the brief. `check` means a person must decide.

## Rules

`rules/india.yaml` holds the rules with their sources and the date they were last checked. To support another country, add another file.

- Ad labels follow [ASCI's influencer guidelines](https://www.ascionline.in/wp-content/uploads/2023/08/GUIDELINES-FOR-INFLUENCER-ADVERTISING-IN-DIGITAL-MEDIA.pdf).
- AI labels follow [ASCI's guidelines on synthetic content](https://foxmandal.in/wp-content/uploads/2026/09/Guidelines-for-Responsible-Labelling-of-Synthetically-Generated-Content-in-Advertising.pdf), which apply [from 29 December 2026](https://www.khaitanco.com/sites/default/files/2026-10/Ergo_ASCI%20Guidelines%20on%20SGC%20Labelling_12%2010%202026.pdf).

**Limits**

- It has not looked at the picture or video. It trusts what the creator says about the label on screen and the AI used.
- It treats the first 125 characters or three lines as visible before "more". That is our estimate, not an ASCI number.
- It reads English labels only. ASCI also allows the language of the ad.
- It does not judge product claims, or the extra rules for health and finance advice.
- An empty result is not legal clearance.

**Status:** working for captions in India. The image check, UAE rules and an API route are planned.
