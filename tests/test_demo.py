import json
from pathlib import Path

from contracts.verify import locate
from demo.build import page

DEMO = Path("demo")


def test_the_page_is_built_from_the_current_files():
    assert (DEMO / "index.html").read_text(encoding="utf-8") == page(), "Run python -m demo.build"


def test_every_highlight_is_a_real_quote_and_mistakes_stay_visible():
    runs = json.loads((DEMO / "runs.json").read_text(encoding="utf-8"))["runs"]
    for run in runs:
        for risk in run["risks"]:
            assert risk["span"] is None or tuple(risk["span"]) == locate(risk["quote"], run["text"])
            assert risk["expected"] in ("red", "amber", "green")


def test_contract_text_cannot_close_the_script_tag():
    assert page({"runs": [{"text": "</script><b>"}]}).count("</script>") == page({"runs": []}).count("</script>")
