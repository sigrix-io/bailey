"""Lesson 2, tools that ask before they act: a solution's tool server, a read, a write that asks, and taking an "always" back.

    pageant record lessons/tools_that_ask.py [--out lessons/out]

It installs ``solutions/harbour-mail-desk``, an assistant for lesson 1's bookshop that works
in its mailbox through one tool server: ``search_mail`` only reads, and ``save_draft``
changes the mailbox, so it asks first. The server is a stand-in (``harbour_mail.py``), put
on Bailey's PATH under the name the solution's ``mcp.json`` starts. As in lesson 1, the
model's answers are scripted, and wherever the lesson is published it says so.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pages
import scripted_bailey
from pageant.studio import Lesson, Studio
from playwright.async_api import Locator

HERE = Path(__file__).resolve().parent
SOLUTION = HERE / "solutions" / "harbour-mail-desk"

ANNIE = "Find Annie's email about returning her novel, and save a draft reply: yes, with a prepaid return label."
OMAR = "Now find Omar's email about delivery to Leeds, and save a draft: 2 to 4 business days."
ANNIE_DRAFT = (
    "Hi Annie,\n\nThank you for writing. Yes, you can send the novel back: we will email you a prepaid "
    "return label today.\n\nThe team at Harbour Lane Books"
)
OMAR_DRAFT = (
    "Hi Omar,\n\nThank you for asking. UK delivery takes 2 to 4 business days.\n\nThe team at Harbour Lane Books"
)

#: What the opening card says the lesson covers, and what the closing one ticks off (see first_solution.py).
LEARN = ["See what each tool may do", "Let it ask you first", "Allow it once, or always", "Take an always back"]
RECAP = ["What each tool may do", "Your yes: once, or always", "An always you can take back"]

#: Everything the lesson says, in one place (see first_solution.py).
NARRATION = {
    "learn": {
        "text": "Bailey, lesson two. See what each tool may do, let it ask you first, allow it once or always, "
        "and take an always back."
    },
    "install": {
        "text": "This assistant works in a shop's mailbox. Install it from a ZIP file, as before.",
        "spoken": "This assistant works in a shop's mailbox. Install it from a zip file, as before.",
    },
    "kinds": {
        "text": "The install screen lists its tools. Searching only reads, so it just runs. Saving a draft changes "
        "something, so it asks you first."
    },
    "key": {"text": "The mailbox needs a key of its own, and only this tool server gets it."},
    "notice": {"text": "A tool server is a program on your computer, so install solutions from people you trust."},
    "job": {"text": "Now ask it to find a customer's email, and draft the reply."},
    "read": {"text": "It searched without asking. Saving the draft waits for you."},
    "ask": {"text": "Here is exactly what it wants to do. Allow it once, always for this assistant, or say no."},
    "allowed": {"text": "Allowed once, it ran this time only. Every tool it used is listed above the answer."},
    "always": {"text": "The next one asks again. Say always, and it stops asking about this tool."},
    "grants": {"text": "Changed your mind? Every tool you allowed always is listed in Settings."},
    "again": {"text": "Press Ask again, and it asks before it runs once more."},
    "recap": {"text": "What each tool may do, your yes, once or always, and an always you can take back."},
    "end": {"text": "Start yours with one command: uvx bailey. Next, lesson three: apps that run a crew."},
}

#: The scripted answers: each searches the mailbox, then saves the draft, which asks first.
REPLIES = [
    {
        "when": "Find Annie's email",
        "calls": [
            {"tool": "search_mail", "args": {"query": "Annie returning a novel"}},
            {"tool": "save_draft", "args": {"email_id": "m-201", "body": ANNIE_DRAFT}},
        ],
        "reply": [
            [
                f'I found Annie\'s email, "Returning a novel", and saved this draft as a reply to it:\n\n{ANNIE_DRAFT}',
                None,
            ],
            ["\n\nIt waits in the mailbox until you send it.", None],
        ],
    },
    {
        "when": "find Omar's email",
        "calls": [
            {"tool": "search_mail", "args": {"query": "Omar delivery Leeds"}},
            {"tool": "save_draft", "args": {"email_id": "m-198", "body": OMAR_DRAFT}},
        ],
        "reply": [[f'Saved as a draft reply to Omar\'s email, "Delivery to Leeds":\n\n{OMAR_DRAFT}', None]],
    },
]


def zipped(folder: Path, into: Path) -> Path:
    path = into / f"{folder.name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(folder).as_posix())
    return path


def view(name: str) -> str:
    return f'.nav-item[data-view="{name}"]'


async def ask_and_wait(s: Studio, message: str) -> Locator:
    """Type a request and send it; the reply, once the write it reaches stops to ask."""

    page = s.page
    await s.click(page.locator("#message"))
    await s.type(page.locator("#message"), message, 14)
    await s.sleep(400)
    await s.click(page.locator("#send"))
    await page.locator("#question").wait_for(state="visible", timeout=60_000)
    await s.sleep(500)
    return page.locator("#messages .message-assistant").last


async def run(s: Studio) -> None:
    page = s.page
    await scripted_bailey.opening(
        s, LEARN, ["See what each tool", "let it ask", "allow it once", "take an always back"]
    )

    await s.chapter("1 · What its tools can do")
    await s.spot(page.locator(".install-from"), 8)
    await s.say("install")
    async with page.expect_file_chooser() as chosen:
        await s.click(page.locator("label[for=install-zip]"))
    await (await chosen.value).set_files(zipped(SOLUTION, s.work))
    await page.locator("#install-card").wait_for(state="visible")

    def section(title: str) -> Locator:
        return page.locator(".install-section", has=page.locator("h3", has_text=title))

    await s.spot(section("Tools").locator(".tool-server"), 8)
    await s.say("kinds")
    await s.spot(page.locator(".install-key"), 8)
    await s.say("key", 900)
    await s.click(page.locator("input[data-variable=HARBOUR_MAIL_KEY]"))
    await s.type(page.locator("input[data-variable=HARBOUR_MAIL_KEY]"), "a-made-up-mailbox-key", 16)
    await s.sleep(900)
    await s.spot(None)
    await s.quiet()
    await s.click(page.locator("#install-confirm"))
    item = page.locator(".assistant-item", has_text="Harbour mail desk")
    await item.wait_for(state="visible")
    await s.click(item.locator("button", has_text="Tools"))
    await page.locator("#tools-card").wait_for(state="visible")
    await s.spot(page.locator("#tools-notice"), 8)
    await s.say("notice")
    await s.spot(None)
    await s.quiet()
    use = item.locator("button", has_text=re.compile(r"^Use$"))
    if await use.count():
        await s.click(use)

    await s.chapter("2 · It asks first")
    await s.click(page.locator(view("chat")))
    await s.say("job", 900)
    reply = await ask_and_wait(s, ANNIE)
    await s.spot(reply.locator(".message-tools"), 6)
    await s.say("read")
    await s.spot(page.locator("#question"), 8, zoom=1)
    await scripted_bailey.thumbnail_of(s, page.locator("#question"))
    await s.say("ask")
    # The question goes once it is answered, so the spotlight on it goes first.
    await s.spot(None)
    await s.click(page.locator("#question button", has_text="Allow once"))
    await (
        page.locator("#messages .message-assistant")
        .last.filter(has_text="waits in the mailbox")
        .wait_for(timeout=60_000)
    )
    await s.sleep(600)
    await s.spot(page.locator("#messages .message-assistant").last.locator(".message-tools"), 6)
    await s.say("allowed")
    await s.spot(None)
    await s.quiet()

    await s.chapter("3 · Always, and taking it back")
    await ask_and_wait(s, OMAR)
    await s.spot(page.locator("#question"), 8)
    await s.say("always", 1800)
    await s.spot(None)
    await s.click(page.locator("#question button", has_text="Always for this assistant"))
    await (
        page.locator("#messages .message-assistant")
        .last.filter(has_text="Saved as a draft reply to Omar")
        .wait_for(timeout=60_000)
    )
    await s.sleep(800)
    await s.spot(None)
    await s.quiet()
    await s.click(page.locator(view("settings")))
    await page.locator("#grant-list .grant").first.wait_for(state="visible")
    await s.spot(page.locator("#grants-card"), 8)
    await s.say("grants")
    await s.say("again", 2200)
    await s.click(page.locator("#grant-list button", has_text="Ask again"))
    await page.wait_for_function("() => document.querySelector('#grants-status').textContent.includes('asks again')")
    await s.spot(page.locator("#grants-card"), 8)
    await s.sleep(1500)
    await s.spot(None)
    await s.quiet()
    await scripted_bailey.ending(
        s,
        "That's lesson two",
        RECAP,
        ["What each tool", "your yes", "an always you"],
        scripted_bailey.GET_BAILEY,
    )


LESSON = Lesson(
    page=pages.TOOLS_THAT_ASK,
    title={
        "kicker": "Bailey · Lesson 2",
        "title": "Tools that ask before they act",
        "sub": "What your assistant's tools may do, and which ask you first",
        "picture": "hello",
    },
    narration=NARRATION,
    run=run,
    app=scripted_bailey.app(REPLIES),
    mark=scripted_bailey.mark(),
    setup=scripted_bailey.picked_up,
    commands={"harbour-mail": (HERE / "harbour_mail.py",)},
    thumbnail={"title": "AI that *asks first*", "brand": "Bailey"},
    **scripted_bailey.STUDIO,
)
