# postcheck

Checks a finished post before it goes live. Plain code reads the caption, so the same post always gets the same answer. The words on a picture are read with OCR, and a vision model answers only yes or no questions from the brief.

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

## Check the picture

```python
from models.client import HttpClient
from postcheck.image import check_image, open_image, read_text

picture = open_image(open("post.jpg", "rb").read())
post = Post(media_label=read_text(picture), ai_uses=[])     # then check(post, brief) as above
check_image(HttpClient(), picture, ["the candle", "a lit flame"])
```

Install the reader with `pip install -e ".[ocr]"`. The model must be able to see: `ollama pull qwen3.5:4b` includes that. It never judges who is in a picture or whether AI made it, and anything but a clear yes goes to a person.

`fix` means the post breaks a rule or the brief. `check` means a person must decide.

## Rules

`rules/india.yaml` holds the rules with their sources and the date they were last checked. To support another country, add another file.

- Ad labels follow [ASCI's influencer guidelines](https://www.ascionline.in/wp-content/uploads/2023/08/GUIDELINES-FOR-INFLUENCER-ADVERTISING-IN-DIGITAL-MEDIA.pdf).
- AI labels follow [ASCI's guidelines on synthetic content](https://foxmandal.in/wp-content/uploads/2026/09/Guidelines-for-Responsible-Labelling-of-Synthetically-Generated-Content-in-Advertising.pdf), which apply [from 29 December 2026](https://www.khaitanco.com/sites/default/files/2026-10/Ergo_ASCI%20Guidelines%20on%20SGC%20Labelling_12%2010%202026.pdf).

**Limits**

- It does not look at videos. It trusts what the creator says about the AI used.
- Very small labels on a picture may be missed. The check then asks for a label, which is the safe mistake.
- It treats the first 125 characters or three lines as visible before "more". That is our estimate, not an ASCI number.
- It reads English labels only. ASCI also allows the language of the ad.
- It does not judge product claims, or the extra rules for health and finance advice.
- An empty result is not legal clearance.

**Status:** working for captions and pictures in India. Video, UAE rules and an API route are planned.
