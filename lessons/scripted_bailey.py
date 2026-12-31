"""Start Bailey for a recording: a data folder of its own, and a scripted model instead of a provider.

    python lessons/scripted_bailey.py <replies.json> [port]

The model is Bailey's own test emulator (``tests/emulated_providers.py``), which speaks each
provider's wire protocol, so the app runs exactly as it does for a person: only the answers
are scripted, so every recording of a lesson comes out the same, with no key and no cost.

``replies.json`` lists the answers a lesson scripts, each for the message that contains its
``when``. A reply loads ``skill`` first, when it names one; then makes its ``calls`` in
order, each a ``{"tool": ..., "args": {...}}`` the app runs or asks the person about, one per
turn as a model makes them; then answers with ``reply``, a list of ``[text, phrase]`` pairs,
citing after a text the passage that holds its phrase, as Bailey asks a model to (``[P3]``),
once per passage. Any other message gets the emulator's own answer, and so does a crew's
task, unless a reply is scripted for it too: each task reaches the model as a message.

A reply whose skill the solution no longer lists is given without what that skill grounds
(its sources and its not-covered notes), as the emulator's own replays are: so a lesson can
show what ``bailey check`` says of a solution that lost one.

With ``LESSON_APP_TASK_SECONDS`` set, an app's environment is a stand-in, made in seconds as
``tests/app_environments.py`` makes one, with the tests' CrewAI and the pinned runner rather
than 250 MB from PyPI, and each of its crew's tasks takes that many seconds.

    python lessons/scripted_bailey.py --cli <arguments>

is the ``bailey`` command itself, ``bailey check`` included, on the scripted model the
recording started (``LESSON_MODEL_URL``): a lesson that films a terminal puts it on the
terminal's PATH as ``bailey``.

A lesson names this script as the app it films through :func:`app`, Pageant's start hook
(sigrix-io/pageant's ``pageant.apps``): Pageant starts it in the recording's work folder and
opens the address it prints. :func:`provider_chosen` is the setup a lesson after the first
starts from, and :func:`mark` is Bailey's own mark for the title cards.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pageant.apps import Command
from pageant.music import Seeded

if TYPE_CHECKING:
    from pageant.studio import Mark, Studio
    from playwright.async_api import Locator

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tests"), str(REPO / "src")]

import emulated_providers as emulator  # noqa: E402

from bailey import server  # noqa: E402

#: The page names Bailey's data folder relative to the recording's work folder, where Pageant
#: starts this script, so it reads "Bailey/keys.enc" rather than the recorder's own folders.
DATA_FOLDER = "Bailey"
#: The recording's own key file, in its own data folder, holds only a made-up key.
PASSPHRASE = "a passphrase for the recording"  # noqa: S105 -- made up, for a key file thrown away
#: Bailey's mark, which its page serves at ``/static/icon.svg``.
ICON = REPO / "src" / "bailey" / "web" / "icon.svg"

#: Slower than the tests' stream, so a viewer sees the answer arrive.
CHUNK_DELAY = 0.045
#: How long the stand-in takes to install an app's libraries, so the page shows it doing so.
STAND_IN_INSTALL_SECONDS = 5.0


def _passages(system: str) -> list[tuple[str, str, str]]:
    """The numbered passages of the documents the request carries whole, as the emulator reads them."""

    if "## Your documents" not in system:
        return []
    return emulator._sent_whole(system.split("## Your documents", 1)[1])


def answer(conversation: emulator.Conversation, replies: Sequence[Mapping[str, Any]]) -> emulator.Turn | None:
    """The scripted model's next turn, or ``None`` when no reply is scripted for the latest message."""

    asked = conversation.user[-1] if conversation.user else ""
    reply = next((reply for reply in replies if reply["when"].lower() in asked.lower()), None)
    if reply is None:
        return None
    done = dict(conversation.turn_results)
    skill = reply.get("skill")
    if skill and not re.search(rf"^- `{re.escape(skill)}`:", conversation.system, re.M):
        # The solution no longer has the skill: the reply comes without what the skill grounds.
        return emulator.Turn(emulator.ungrounded(_written(reply, conversation.system)))
    if skill and "load_skill" in conversation.tools and "load_skill" not in done:
        return emulator.Turn("", [emulator.Call(emulator._new_id("call"), "load_skill", {"name": skill})])
    for call in reply.get("calls", ()):
        if call["tool"] not in done:
            if call["tool"] not in conversation.tools:
                # As a provider refuses a call to a tool it was not offered: the lesson no longer fits the app.
                raise emulator.Violation(f"the script calls {call['tool']!r}; offered: {conversation.tools}")
            return emulator.Turn("", [emulator.Call(emulator._new_id("call"), call["tool"], dict(call["args"]))])
    return emulator.Turn(_written(reply, conversation.system))


def _written(reply: Mapping[str, Any], system: str) -> str:
    """A reply's text, citing after each part the passage that holds its phrase, once per passage."""

    passages = _passages(system)
    text = ""
    for part, phrase in reply["reply"]:
        text += part
        number = next((number for number, _, body in passages if phrase and phrase in body), None)
        if number is not None and f"[P{number}]" not in text:
            text += f" [P{number}]"
    return text


def use_stand_in_environments(task_seconds: float) -> None:
    """Every app runs in a stand-in environment, made as ``tests/app_environments.py`` makes one."""

    from app_environments import STAND_INS

    from bailey import apps

    def build(self: apps.VirtualEnvironments, requirements: bytes) -> None:
        folder = self._folder(requirements)
        try:
            shutil.rmtree(folder, ignore_errors=True)
            self.root.mkdir(parents=True, exist_ok=True)
            # This Python's own venv module, with nothing downloaded.
            subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder)], check=True)  # noqa: S603
            purelib = subprocess.run(  # noqa: S603 -- the environment's own Python, a fixed argv
                [str(self.python(requirements)), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            # The stand-in CrewAI first, then this Python's packages: the pinned runner and its libraries.
            reached = [STAND_INS, Path(sysconfig.get_paths()["purelib"])]
            (Path(purelib) / "bailey_lesson_paths.pth").write_text("".join(f"{path}\n" for path in reached), "utf-8")
            (folder / "requirements.txt").write_bytes(requirements)
            time.sleep(STAND_IN_INSTALL_SECONDS)
            (folder / ".ready").write_text("a stand-in, made by lessons/scripted_bailey.py\n", encoding="utf-8")
        except (OSError, subprocess.SubprocessError) as error:
            with self._lock:
                self._failed[folder.name] = f"The stand-in environment failed: {error}"

    def variables(self: apps.VirtualEnvironments) -> dict[str, str]:
        # Read by the stand-in CrewAI, which waits this long on each task.
        return {"STAND_IN_TASK_SECONDS": str(task_seconds)}

    apps.VirtualEnvironments._build = build
    apps.VirtualEnvironments.variables = variables


def cli(arguments: list[str]) -> int:
    """``bailey`` as a person runs it in a terminal, with each provider's address the scripted model's.

    ``bailey doctor`` prints the data folder, which Bailey names in full: here it is named from the
    folder the terminal runs in, so it reads "Bailey" in every recording, as the key file does.
    """

    from bailey import doctor, settings
    from bailey.cli import main as bailey

    base = os.environ["LESSON_MODEL_URL"]
    for name, address in (("anthropic", base + "/anthropic"), ("openai", base + "/openai/v1")):
        settings._BY_ID[name] = dataclasses.replace(settings._BY_ID[name], base_url=address)
    here, folder_of = Path.cwd(), doctor.data_folder

    def data_folder(*args: Any, **kwargs: Any) -> Path:
        return named_from(here, folder_of(*args, **kwargs))

    doctor.data_folder = data_folder
    return bailey(arguments)


def named_from(here: Path, folder: Path) -> Path:
    """``folder`` named from ``here`` when it is inside it, and in full otherwise."""

    return folder.relative_to(here) if folder.is_relative_to(here) else folder


def keys_named_from(here: Path, open_keys: Callable[..., Any]) -> Callable[..., Any]:
    """``bailey.keys.open_keys``, naming the key file from ``here``, the folder a recording starts Bailey in.

    Bailey names its data folder in full (``bailey.paths``), and a recording's is in a temporary
    folder of the recorder's own. Named from the work folder, the page calls the key file
    "Bailey/keys.enc" in every recording (``lessons/README.md``).
    """

    def opened(folder: Path, **kwargs: Any) -> Any:
        return open_keys(named_from(here, folder), **kwargs)

    return opened


def app(replies: Sequence[Mapping[str, Any]] = (), *, app_task_seconds: float | None = None) -> Command:
    """The app a lesson films: this script, so Bailey on a scripted model, in a data folder of its own.

    ``replies`` are the model's scripted answers, written into the work folder for it to read.
    With ``app_task_seconds``, an app's environment is a stand-in and each of its crew's tasks
    takes that long. The scripted model's address goes into the filmed terminal's environment,
    for ``--cli``. Every lesson starts on Chat, which the page opens once its settings have
    loaded; its menu shows a moment earlier, and a click then would open another view first.
    """

    env = {"BAILEY_HOME": DATA_FOLDER, "BAILEY_KEYS": "file", "BAILEY_PASSPHRASE": PASSPHRASE}
    if app_task_seconds is not None:
        env["LESSON_APP_TASK_SECONDS"] = str(app_task_seconds)
    return Command(
        argv=[sys.executable, Path(__file__).resolve(), "replies.json"],
        address=r"Open it at (http://127\.0\.0\.1:\d+/#token=\S+)",
        env=env,
        files={"replies.json": json.dumps(list(replies))},
        exports={"LESSON_MODEL_URL": r"Scripted model at (\S+)"},
        ready='[data-panel="chat"]',
    )


def mark() -> Mark:
    """Bailey's own mark on a lesson's title cards, at the address its page serves it."""

    from pageant.studio import Mark  # the record extra's; a lesson file has it loaded already

    return Mark("/static/icon.svg", ICON)


#: Rix, Sigrix's mascot, on a lesson's cards and its YouTube thumbnail: a pose each, drawn still.
PICTURES = {pose: REPO / "lessons" / "pictures" / f"rix-{pose}.svg" for pose in ("hello", "wink")}
#: What a lesson asks of the studio beside its own steps: the camera, up to twice as large on what a spotlight
#: shows, since the page's text is small on a phone; the chapter label down a few seconds after its chapter
#: starts; a music bed of the lesson's own; Rix; and "uvx" and "sigrix.io" said as people say them.
STUDIO: dict[str, Any] = {
    "zoom": 2.0,
    "label_seconds": 4.0,
    "music": Seeded(),
    "pictures": PICTURES,
    "pronounce": {"sigrix.io": "sigrix dot I O", "uvx": "U V X"},
}


def allow_card_pictures(headers: Sequence[tuple[bytes, bytes]]) -> tuple[tuple[bytes, bytes], ...]:
    """Bailey's response headers, for a recording alone: its policy also lets the page draw a ``data:`` picture.

    A card's picture reaches the page as a ``data:`` address (Pageant's ``Lesson.pictures``), which Bailey's own
    policy refuses, as it should. Nothing else in the policy changes, and Bailey itself is not changed at all.
    """

    allowed = tuple(
        (
            name,
            value.replace(b"img-src 'self'", b"img-src 'self' data:") if name == b"content-security-policy" else value,
        )
        for name, value in headers
    )
    if allowed == tuple(headers):
        raise RuntimeError("Bailey's content security policy no longer reads img-src 'self', so no card can show Rix.")
    return allowed


#: How much larger than life a lesson films the page, as a person presses Ctrl and + in their browser.
CLOSER = 1.4


async def closer(s: Studio, by: float = CLOSER) -> None:
    """The page drawn larger, so its text is read on a phone; the cards and captions keep their size."""

    await s.page.evaluate("zoom => { document.body.style.zoom = zoom; }", by)


async def opening(s: Studio, learn: Sequence[str], at: Sequence[str]) -> None:
    """The title card with what the lesson covers, each point up as the ``learn`` line reaches its phrase in ``at``."""

    await s.sleep(400)
    await s.tell({**s.lesson.title, "points": list(learn)}, "learn", 500, at)
    await s.card(None, 600)


async def ending(s: Studio, title: str, recap: Sequence[str], at: Sequence[str], sub: str) -> None:
    """What the lesson showed, ticked off as the ``recap`` line names it, then the command that starts Bailey.

    The last card is held long enough for YouTube's end screen, which takes a video's last 5 to 20 seconds.
    """

    await s.chapter(None)
    card = {"kicker": "Recap", "title": title, "mark": "", "points": list(recap), "checks": True, "picture": "wink"}
    await s.tell(card, "recap", 500, at)
    await s.card({"kicker": "Your turn", "title": "uvx bailey", "sub": sub, "picture": "hello"})
    await s.voice("end", 3000)


async def thumbnail_of(s: Studio, part: Locator, margin: float = 16) -> None:
    """The YouTube thumbnail's picture, cropped to ``part`` of the page: one too small in the whole frame to be read.

    For a part the camera has not moved in on (``spot(..., zoom=1)``), so its place on the page is its place in the frame.
    """

    from pageant.mixdown import ffmpeg
    from pageant.studio import THUMBNAIL_SHOT

    await s.thumbnail()
    shot, whole = s.work / THUMBNAIL_SHOT, s.work / "thumbnail-whole.jpg"
    box, screen = await part.bounding_box(), s.page.viewport_size
    if not shot.is_file() or box is None or screen is None:
        return  # a rehearsal, or a recording with its captions drawn in, takes no thumbnail
    # The thumbnail's page lets the picture's right edge run off the frame, so there is more margin there.
    left, top = max(0.0, box["x"] - margin), max(0.0, box["y"] - margin)
    right = min(screen["width"], box["x"] + box["width"] + 3 * margin)
    bottom = min(screen["height"], box["y"] + box["height"] + margin)
    across, down = screen["width"], screen["height"]
    crop = f"crop=iw*{(right - left) / across}:ih*{(bottom - top) / down}:iw*{left / across}:ih*{top / down}"
    shot.replace(whole)
    ffmpeg("-i", str(whole), "-vf", crop, "-q:v", "2", str(shot))


#: The line under "uvx bailey" on a lesson's last card.
GET_BAILEY = "Free and open source · sigrix.io/open-source/bailey"


async def provider_chosen(s: Studio) -> None:
    """A lesson's setup for where lesson 1 left off: Anthropic chosen, a made-up key saved, on Assistants."""

    page = s.page
    await page.locator('.nav-item[data-view="settings"]').click()
    await page.locator("#provider-choices label", has_text="Anthropic").click()
    await page.locator("#provider-form button[type=submit]").click()
    await page.locator("#key-card").wait_for(state="visible")
    await page.locator("#key").fill("a-made-up-key-for-the-recording")
    await page.locator("#key-form button[type=submit]").click()
    await page.wait_for_function("() => document.querySelector('#key-status').textContent.trim().length > 0")
    await page.locator('.nav-item[data-view="assistants"]').click()


async def picked_up(s: Studio) -> None:
    """Where lesson 1 left off, with the page drawn larger."""

    await provider_chosen(s)
    await closer(s)


def main() -> int:
    if sys.argv[1:2] == ["--cli"]:
        return cli(sys.argv[2:])
    replies = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    emulators_turn = emulator.next_turn

    def scripted_turn(conversation: emulator.Conversation) -> emulator.Turn:
        return answer(conversation, replies) or emulators_turn(conversation)

    emulator.CHUNK_DELAY = CHUNK_DELAY
    emulator.next_turn = scripted_turn
    if os.environ.get("LESSON_APP_TASK_SECONDS"):
        use_stand_in_environments(float(os.environ["LESSON_APP_TASK_SECONDS"]))
    base = emulator.serve_in_background()
    # For a terminal the lesson films: its `bailey` reaches the same scripted model (cli, above).
    sys.stdout.write(f"Scripted model at {base}\n")
    sys.stdout.flush()
    app_state = server.AppState

    def scripted_state(*args: Any, **kwargs: Any) -> server.AppState:
        # Each provider's address is the emulator's, as the tests point them (AppState.base_urls).
        kwargs.setdefault("base_urls", {"anthropic": base + "/anthropic", "openai": base + "/openai/v1"})
        return app_state(*args, **kwargs)

    server.AppState = scripted_state
    server.SECURITY_HEADERS = allow_card_pictures(server.SECURITY_HEADERS)
    server.open_keys = keys_named_from(Path.cwd(), server.open_keys)
    return server.serve(port=int(sys.argv[2]) if len(sys.argv) > 2 else 0, open_browser=False)


if __name__ == "__main__":
    sys.exit(main())
