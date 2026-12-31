"""Lesson 1, your first solution: choose an AI, install a solution from a file, give it documents and a job.

    pageant record lessons/first_solution.py [--out lessons/out]

It installs the bookshop solution from Bailey's own tests (``tests/fixtures/grounded-replies``),
zipped as a download is, and gives it the first of that solution's own examples to answer.
The answer is scripted: the lesson shows where things are and what they do, not how well a
model writes, and wherever it is published it says so.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pages
import scripted_bailey
from pageant.studio import Lesson, Studio
from playwright.async_api import Locator

REPO = Path(__file__).resolve().parents[1]
SOLUTION = REPO / "tests" / "fixtures" / "grounded-replies"
EMAIL = (
    "Customer email:\nHello, the novel I ordered arrived last week, but I did not enjoy it. Can I send it back?\nAnnie"
)

#: What the opening card says the lesson covers, one point a chapter, each up as the voice names it.
LEARN = ["Choose your AI", "Install a solution", "Give it your documents", "Get an answer you can check"]
#: What the closing card ticks off before the end card.
RECAP = ["The AI you choose", "Your own documents", "Answers with their source"]

#: Everything the lesson says, in one place: the caption shown, and what the voice says where the
#: caption's spelling would be misread (the voice spells out "ZIP"). A translation is this table.
NARRATION = {
    "learn": {
        "text": "Bailey, lesson one. Choose your AI, install a solution, give it your documents, and get an "
        "answer you can check."
    },
    "nav": {"text": "Bailey is a free, open-source AI assistant that runs on your computer."},
    "provider": {"text": "First, choose its AI: Anthropic, OpenAI, or a local model."},
    "key": {"text": "Paste your key. It stays on this computer, in the keychain or an encrypted file."},
    "install": {
        "text": "A solution is a ready-made package for one job. Install one from a ZIP file or a folder.",
        "spoken": "A solution is a ready-made package for one job. Install one from a zip file, or a folder.",
    },
    "screen": {
        "text": "Before anything is written, Bailey shows you the keys it needs…",
        "spoken": "Before anything is written, Bailey shows you the keys it needs,",
    },
    "docs": {"text": "…the documents it asks for…", "spoken": "the documents it asks for,"},
    "skills": {"text": "…and the skills it brings.", "spoken": "and the skills it brings."},
    "unverified": {"text": "It came from a file, so it's marked Unverified: nobody has checked it yet."},
    "installed": {"text": "One click, and it's installed."},
    "samples": {"text": "This one answers a shop's email, so give it the shop's policies and FAQ."},
    "indexed": {"text": "Your documents are indexed here, on your computer."},
    "job": {"text": "Now a real job: a customer wants to return a book."},
    "skill": {"text": "It loads the skill it needs, and answers from the documents."},
    "answer": {"text": "Thirty days, a prepaid label, a refund in five business days: all from the shop's policy."},
    "cite": {"text": "Don't take its word for it. Open the source."},
    "passage": {"text": "There is the passage it came from."},
    "meta": {"text": "And the cost, on your own key: less than a cent."},
    "recap": {"text": "The AI you choose, your own documents, and answers with their source."},
    "end": {"text": "Start yours with one command: uvx bailey. Next, lesson two: tools that ask before they act."},
}

#: The scripted answer to the email: the solution's own example, citing the passage it rests on.
REPLIES = [
    {
        "when": "Can I send it back?",
        "skill": "quote-sources",
        "reply": [
            ["Hi Annie,\n\nThank you for writing, and sorry the novel was not for you. ", None],
            [
                "Yes, you can send it back within 30 days of delivery, in the condition it arrived, for any reason",
                "30 days of delivery",
            ],
            [". Reply to your order confirmation and we will send you a prepaid return label", "prepaid return label"],
            [
                ", and we refund your original payment method within 5 business days of the book reaching us",
                "5 business days of receiving",
            ],
            [".\n\nThe team at Harbour Lane Books", None],
        ],
    }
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

    def view(name: str) -> str:
        return f'.nav-item[data-view="{name}"]'

    await s.sleep(400)
    await s.tell(
        {**LESSON.title, "points": LEARN},
        "learn",
        500,
        ["Choose your AI", "install a solution", "give it your documents", "get an answer"],
    )
    await s.card(None, 600)

    await s.chapter("Meet Bailey")
    await s.say("nav", 3600)
    await s.click(page.locator("#open-settings"))

    await s.chapter("1 · Choose your AI")
    await s.spot(page.locator("#provider-form fieldset"), 8)
    await s.say("provider")
    await s.click(page.locator("#provider-choices label", has_text="Anthropic"))
    await s.click(page.locator("#provider-form button[type=submit]"))
    await page.locator("#key-card").wait_for(state="visible")
    await s.spot(page.locator("#key-card"), 8)
    await s.say("key", 900)
    await s.click(page.locator("#key"))
    await s.type(page.locator("#key"), "a-made-up-key-for-the-recording", 16)
    await s.click(page.locator("#key-form button[type=submit]"))
    await page.wait_for_function("() => document.querySelector('#key-status').textContent.trim().length > 0")
    await s.sleep(900)
    await s.spot(None)

    await s.chapter("2 · Install a solution")
    await s.click(page.locator(view("assistants")))
    await s.spot(page.locator(".install-from"), 8)
    await s.say("install")
    async with page.expect_file_chooser() as chosen:
        await s.click(page.locator("label[for=install-zip]"))
    await (await chosen.value).set_files(zipped(SOLUTION, s.work))
    await page.locator("#install-card").wait_for(state="visible")

    def section(title: str) -> Locator:
        return page.locator(".install-section", has=page.locator("h3", has_text=title))

    await s.spot(section("Keys it needs"), 8)
    await s.say("screen")
    await s.spot(section("Documents it asks you for"), 8)
    await s.say("docs")
    await s.spot(section("Skills"), 8)
    await s.say("skills")
    await s.spot(page.locator("#install-title .unverified"), 6)
    await s.say("unverified")
    await s.spot(None)
    await s.click(page.locator("#install-confirm"))
    item = page.locator(".assistant-item", has_text="Grounded replies")
    await item.wait_for(state="visible")
    await s.spot(item, 8)
    await s.say("installed")

    await s.chapter("3 · Give it your documents")
    await s.spot(None)
    await s.click(item.locator("button", has_text="Documents"))
    await page.locator("#knowledge-card").wait_for(state="visible")
    await s.spot(page.locator("#knowledge-slots"), 8)
    await s.say("samples", 2600)
    samples = page.locator("#knowledge-slots button", has_text="Use the sample")
    for left in range(await samples.count(), 0, -1):
        await s.click(samples.first)
        await page.wait_for_function(
            "left => [...document.querySelectorAll('#knowledge-slots button')]"
            ".filter(button => button.textContent.includes('Use the sample')).length < left",
            arg=left,
        )
        await s.sleep(300)
    await s.say("indexed")
    await s.spot(None)
    await s.quiet()
    use = item.locator("button", has_text=re.compile(r"^Use$"))
    if await use.count():
        await s.click(use)

    await s.chapter("4 · Get an answer you can check")
    await s.click(page.locator(view("chat")))
    await s.say("job", 600)
    await s.click(page.locator("#message"))
    await s.type(page.locator("#message"), EMAIL, 16)
    await s.click(page.locator("#send"))
    reply = page.locator("#messages .message-assistant").last
    await reply.wait_for(state="visible")
    await s.say("skill")
    citations = reply.locator(".citations")
    await citations.wait_for(state="visible", timeout=60_000)
    await s.spot(reply, 8)
    await s.say("answer")
    await s.spot(citations, 8)
    await s.say("cite")
    await s.click(citations.locator("summary").first)
    await s.sleep(300)
    # The passage opens inside the spotlight, which is drawn again around all of it.
    await s.spot(citations, 8)
    await s.thumbnail()
    await s.say("passage")
    await s.sleep(900)
    await s.spot(reply.locator(".message-meta"), 6)
    await s.say("meta")
    await s.spot(None)
    await s.quiet()

    await s.chapter(None)
    await s.tell(
        {
            "kicker": "Recap",
            "title": "That's lesson one",
            "mark": "",
            "points": RECAP,
            "checks": True,
            "picture": "wink",
        },
        "recap",
        500,
        ["The AI you choose", "your own documents", "answers with"],
    )
    await s.card(
        {
            "kicker": "Your turn",
            "title": "uvx bailey",
            "sub": "Free and open source · sigrix.io/open-source/bailey",
            "picture": "hello",
        }
    )
    # Held long enough for YouTube's end screen, which takes the video's last 5 to 20 seconds.
    await s.voice("end", 3000)


LESSON = Lesson(
    page=pages.FIRST_SOLUTION,
    title={
        "kicker": "Bailey · Lesson 1",
        "title": "Your first solution",
        "sub": "An AI assistant on your own computer, with your own key",
        "picture": "hello",
    },
    narration=NARRATION,
    run=run,
    setup=scripted_bailey.closer,
    app=scripted_bailey.app(REPLIES),
    mark=scripted_bailey.mark(),
    # Its YouTube cut's thumbnail (``record --youtube``), under the title card's kicker.
    thumbnail={"title": "AI that shows *its sources*", "picture": "hello", "brand": "Bailey"},
    **scripted_bailey.STUDIO,
)
