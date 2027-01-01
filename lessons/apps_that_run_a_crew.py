"""Lesson 3, apps that run a crew: a solution's app, its environment set up once, and a run of its crew.

    pageant record lessons/apps_that_run_a_crew.py [--out lessons/out]

It installs ``solutions/harbour-weekly-digest``, lesson 1's bookshop again, whose app is a
crew of two: one agent picks the week's highlights, the other writes the newsletter. The
app's environment is a stand-in, made in seconds rather than downloaded (``app_task_seconds``
below, and ``scripted_bailey.py``), and its crew's answers are scripted, as the model's are
in every lesson; wherever the lesson is published it says so.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pages
import scripted_bailey
from pageant.studio import Lesson, Studio
from playwright.async_api import Locator

HERE = Path(__file__).resolve().parent
SOLUTION = HERE / "solutions" / "harbour-weekly-digest"

NOTES = (
    "New this week: The Lighthouse Keeper by Mara Quinn.\n"
    "This Saturday at 11am: story time for under-sevens.\n"
    "Staff pick: Salt and Stone, a walking book about the Cornish coast."
)
NEWSLETTER = (
    "Hello from Harbour Lane Books.\n\n"
    "New on our shelves this week is The Lighthouse Keeper by Mara Quinn.\n\n"
    "This Saturday at 11am there is story time for under-sevens: bring a little one and settle in.\n\n"
    "Our staff pick is Salt and Stone, a walking book about the Cornish coast, for anyone with a long walk "
    "in mind.\n\n"
    "See you in the shop,\nThe team at Harbour Lane Books"
)

#: What the opening card says the lesson covers, and what the closing one ticks off (see first_solution.py).
LEARN = ["Install an app", "Set it up once", "Give it your notes", "Watch its crew work"]
RECAP = ["An app, installed like any solution", "Set up once", "A crew of agents, on your own key"]

#: Everything the lesson says, in one place (see first_solution.py).
NARRATION = {
    "learn": {
        "text": "Bailey, lesson three. Install an app, set it up once, give it your notes, and watch its crew of "
        "AI agents work."
    },
    "install": {"text": "Some solutions bring an app: a small program whose crew of AI agents shares one job."},
    "apps": {"text": "The install screen names the app, and what it needs to run."},
    "key": {"text": "It runs on your own AI key, which Bailey hands it from Settings."},
    "trust": {"text": "An app is a program its seller wrote, so install solutions from people you trust."},
    "prepare": {
        "text": "Before its first run, it needs its libraries: about 250 MB, downloaded once.",
        "spoken": "Before its first run, it needs its libraries: about 250 megabytes, downloaded once.",
    },
    "installing": {"text": "A first install takes a few minutes. It's shortened here."},
    "open": {"text": "Once they are in, open the app."},
    "form": {"text": "This is the app's own form. Give it three lines of notes."},
    "crew": {"text": "One agent picks the highlights, then the other writes the newsletter."},
    "result": {"text": "Three lines of notes in, and a newsletter out."},
    "usage": {"text": "Under it, what the run used, on your own key."},
    "recap": {"text": "An app, installed like any solution, set up once, and a crew of agents on your own key."},
    "end": {
        "text": "Start yours with one command: uvx bailey. Next, lesson four: check a solution before you share it."
    },
}

#: The crew's scripted answers: each of its two tasks reaches the model as a message.
REPLIES = [
    {
        "when": "Pick this week's three highlights",
        "reply": [
            [
                "1. New arrival: The Lighthouse Keeper by Mara Quinn.\n"
                "2. Event: story time for under-sevens, this Saturday at 11am.\n"
                "3. Staff pick: Salt and Stone, a walking book about the Cornish coast.",
                None,
            ]
        ],
    },
    {"when": "Write this week's newsletter", "reply": [[NEWSLETTER, None]]},
]


def zipped(folder: Path, into: Path) -> Path:
    path = into / f"{folder.name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(folder).as_posix())
    return path


async def run(s: Studio) -> None:
    page = s.page
    await scripted_bailey.opening(
        s, LEARN, ["Install an app", "set it up once", "give it your notes", "watch its crew"]
    )

    await s.chapter("1 · An app in a solution")
    await s.spot(page.locator(".install-from"), 8)
    await s.say("install")
    async with page.expect_file_chooser() as chosen:
        await s.click(page.locator("label[for=install-zip]"))
    await (await chosen.value).set_files(zipped(SOLUTION, s.work))
    await page.locator("#install-card").wait_for(state="visible")

    def section(title: str) -> Locator:
        return page.locator(".install-section", has=page.locator("h3", has_text=title))

    await s.spot(section("Apps").locator(".app-entry"), 8)
    await s.say("apps")
    await s.spot(page.locator(".install-key", has_text="ANTHROPIC_API_KEY"), 8)
    await s.say("key")
    await s.spot(page.locator("#install-notices .notice-card", has_text="apps is a program"), 8)
    await s.say("trust")
    await s.spot(None)
    await s.quiet()
    await s.click(page.locator("#install-confirm"))

    await s.chapter("2 · Set it up once")
    entry = page.locator("#apps-list .app-entry", has_text="Digest")
    await entry.wait_for(state="visible")
    await s.sleep(400)
    # The list, not the entry: Bailey draws the entry anew as its libraries go in, and a spotlight on it would go too.
    apps = page.locator("#apps-list")
    await s.spot(apps, 8)
    await s.say("prepare")
    await s.click(entry.locator("button", has_text="Install its libraries"))
    await entry.filter(has_text="Installing its libraries").wait_for(timeout=30_000)
    await s.spot(apps, 8)
    await s.say("installing")
    opener = entry.locator("button", has_text="Open")
    await opener.wait_for(state="visible", timeout=120_000)
    await s.spot(opener, 6)
    await s.say("open", 1200)
    await s.click(opener)
    await page.locator("#app-run .run-field-control").first.wait_for(state="visible", timeout=60_000)
    await s.spot(None)
    await s.quiet()

    await s.chapter("3 · Run its crew")
    field = page.locator("#app-run .run-field").first
    await s.spot(field, 8)
    await s.say("form", 1200)
    control = field.locator(".run-field-control")
    await s.click(control)
    await s.type(control, NOTES, 12)
    await s.sleep(500)
    await s.spot(None)
    await s.click(page.locator("#app-run button.run-go"))
    await page.locator("#app-run .run-timeline-entry").first.wait_for(state="visible", timeout=60_000)
    steps = page.locator("#app-run .run-timeline")
    await s.spot(steps, 8)
    await s.say("crew")
    # The spotlight is drawn again around the steps as they arrive.
    await steps.filter(has_text="write_newsletter").wait_for(timeout=120_000)
    await s.spot(steps, 8)
    result = page.locator("#app-run .run-result-rendered")
    await result.filter(has_text="See you in the shop").wait_for(timeout=120_000)
    await s.sleep(1200)
    await s.spot(result, 8)
    await s.thumbnail()
    await s.say("result")
    await s.sleep(1500)
    await s.spot(page.locator("#app-run .run-output").get_by_text("Usage"), 8)
    await s.say("usage")
    await s.spot(None)
    await s.quiet()
    await scripted_bailey.ending(
        s,
        "That's lesson three",
        RECAP,
        ["An app", "set up once", "a crew of agents"],
        scripted_bailey.GET_BAILEY,
    )


LESSON = Lesson(
    page=pages.APPS_THAT_RUN_A_CREW,
    title={
        "kicker": "Bailey · Lesson 3",
        "title": "Apps that run a crew",
        "sub": "Give an app your notes, and its AI agents share the work",
        "picture": "hello",
    },
    narration=NARRATION,
    run=run,
    app=scripted_bailey.app(REPLIES, app_task_seconds=3.0),
    mark=scripted_bailey.mark(),
    setup=scripted_bailey.picked_up,
    thumbnail={"title": "Notes in, *newsletter out*", "picture": "hello", "brand": "Bailey"},
    **scripted_bailey.STUDIO,
)
