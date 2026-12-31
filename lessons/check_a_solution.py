"""Lesson 4, check a solution: ``bailey doctor`` and ``bailey check``, from a terminal.

    pageant record lessons/check_a_solution.py [--out lessons/out]

It films the terminal (``terminal.html``), where each command is typed and then really run:
``bailey`` is Bailey's own command line, put on the terminal's PATH pointed at the scripted
model (``scripted_bailey.py --cli``), with the provider and key the setup saved in Settings.
It checks lesson 1's bookshop solution, whose seven cases pass, then a draft of it that lost
its quote-sources skill, whose examples then fail, each with its reason. The scripted answers
to the examples are the solution's own example replies; ``bailey check``'s verdicts are its own.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path

import pages
import scripted_bailey
from pageant.studio import Lesson, Studio
from playwright.async_api import Locator

HERE = Path(__file__).resolve().parent
SOLUTION = HERE.parent / "tests" / "fixtures" / "grounded-replies"
DRAFT = "grounded-replies-draft"

#: What the opening card says the lesson covers, and what the closing one ticks off (see first_solution.py).
LEARN = ["Check your machine", "Check a solution", "See what a failure looks like"]
RECAP = ["A machine that's ready", "A solution that's been checked", "A reason for every failure"]

#: How much larger the terminal is drawn, with room for a whole check above the captions; and its lines no
#: wider than their words, so the camera moves in on what a spotlight shows.
TERMINAL_CLOSER = 1.1
HUG_THE_WORDS = "#screen .line { width: fit-content; }"

#: Everything the lesson says, in one place (see first_solution.py).
NARRATION = {
    "learn": {"text": "Bailey, lesson four. Check your machine, check a solution, and see what a failure looks like."},
    "doctor_intro": {"text": "Bailey has two commands for your terminal. First, bailey doctor."},
    "doctor": {"text": "It goes through what Bailey needs, and says how to fix anything missing."},
    "keychain": {"text": "This machine has no keychain, so it says what Bailey does instead."},
    "ready": {"text": "And it's ready."},
    "check_intro": {"text": "Next, bailey check. Run it before you share a solution."},
    "cases": {
        "text": "It runs the solution's own examples, then asks each document a question it answers, and one that "
        "nothing answers."
    },
    "passed": {"text": "Seven cases, and every one passed."},
    "cost": {"text": "It says what the check cost, too: about two cents, on your own key."},
    "draft_intro": {"text": "Now a draft of the same solution, which lost the skill that quotes the shop's documents."},
    "fails": {"text": "Three cases fail, and each one says why."},
    "ci": {"text": "A failed case makes it exit with an error, so a script or a CI job can stop there."},
    "recap": {"text": "A machine that's ready, a solution that's been checked, and a reason for every failure."},
    "end": {"text": "Start yours with one command: uvx bailey. All four lessons are on sigrix.io."},
}

#: The scripted answers to the solution's examples are its own example replies, which follow its
#: quote-sources skill; a draft without the skill gets them without what the skill grounds.
REPLIES = [
    {"when": example["input"], "skill": "quote-sources", "reply": [[example["output"], None]]}
    for example in json.loads((SOLUTION / "assistant.json").read_text(encoding="utf-8"))["examples"]
]


def lay_out(work: Path) -> None:
    """The solution, and its draft without the quote-sources skill, beside each other."""

    shutil.copytree(SOLUTION, work / SOLUTION.name)
    draft = work / DRAFT
    shutil.copytree(SOLUTION, draft)
    shutil.rmtree(draft / "skills" / "quote-sources")
    described = json.loads((draft / "assistant.json").read_text(encoding="utf-8"))
    described["skills"] = [skill for skill in described["skills"] if skill["name"] != "quote-sources"]
    (draft / "assistant.json").write_text(json.dumps(described, indent=2) + "\n", encoding="utf-8")


async def setup(s: Studio) -> None:
    await scripted_bailey.provider_chosen(s)
    lay_out(s.work)
    await s.terminal("bailey — ~/shop", "~/shop")
    await scripted_bailey.closer(s, TERMINAL_CLOSER)
    await s.page.add_style_tag(content=HUG_THE_WORDS)


async def run(s: Studio) -> None:
    page = s.page

    def output_of(command: str) -> Locator:
        return page.locator("#screen .block", has=page.locator(".typed", has_text=command)).locator(".out")

    def line(text: str) -> Locator:
        return page.locator("#screen .line", has_text=text).last

    await scripted_bailey.opening(s, LEARN, ["Check your machine", "check a solution", "see what a failure"])

    await s.chapter("1 · Is this machine ready?")
    await s.say("doctor_intro", 1200)
    await s.shell("bailey doctor")
    await s.spot(output_of("bailey doctor"), 4)
    await s.say("doctor")
    await s.spot(line("encrypted file instead"), 2)
    await s.say("keychain")
    await s.spot(line("has everything Bailey requires"), 2)
    await s.say("ready")
    await s.spot(None)
    await s.quiet()
    await s.shell("clear", 60)

    await s.chapter("2 · Check a solution")
    await s.say("check_intro", 1200)
    checking = asyncio.create_task(s.shell("bailey check grounded-replies"))
    await s.sleep(2500)
    await s.say("cases")
    await checking
    await s.spot(line("cases passed"), 2)
    await s.say("passed")
    await s.spot(line("It took"), 2)
    await s.say("cost")
    await s.spot(None)
    await s.quiet()
    await s.shell("clear", 60)

    await s.chapter("3 · When a case fails")
    await s.say("draft_intro", 1200)
    await s.shell(f"bailey check {DRAFT}")
    await s.spot(output_of(f"bailey check {DRAFT}"), 4)
    await s.thumbnail()
    await s.say("fails")
    await s.spot(line("cases failed"), 2)
    await s.say("ci")
    await s.spot(None)
    await s.quiet()
    await scripted_bailey.ending(
        s,
        "That's lesson four",
        RECAP,
        ["A machine", "a solution", "a reason"],
        scripted_bailey.GET_BAILEY,
    )


LESSON = Lesson(
    page=pages.CHECK_A_SOLUTION,
    title={
        "kicker": "Bailey · Lesson 4",
        "title": "Check a solution",
        "sub": "Two commands that tell you it works, before you share it",
        "picture": "hello",
    },
    narration=NARRATION,
    run=run,
    app=scripted_bailey.app(REPLIES),
    mark=scripted_bailey.mark(),
    setup=setup,
    commands={"bailey": (HERE / "scripted_bailey.py", "--cli")},
    thumbnail={"title": "Test your AI *before you share it*", "picture": "hello", "brand": "Bailey"},
    **scripted_bailey.STUDIO,
)
