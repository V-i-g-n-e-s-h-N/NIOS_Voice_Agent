"""Check every part of the tutor, and show which part is broken and how to fix it.   python check.py

It asks Gemini one short question, so it uses a little of the free quota. It does not use the microphone or change any files.
"""
import asyncio
import importlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
os.chdir(ROOT)
sys.path[:0] = [str(ROOT / "rag"), str(ROOT / "pipecat_bot")]


class Problem(Exception):
    """Something is wrong, and we know how to fix it"""


def check_python():
    if sys.version_info[:2] != (3, 12):
        raise Problem(f"This is Python {sys.version.split()[0]}. Install Python 3.12 and set up the project again.")
    return sys.version.split()[0]


def check_libraries():
    try:
        from loguru import logger
        logger.remove()  # hide the log messages of Pipecat
    except ImportError:
        pass  # the loop below reports what is missing
    for name in ("numpy", "fastembed", "pymupdf", "httpx", "dotenv", "google.genai", "aiortc", "pipecat.runner.run"):
        try:
            importlib.import_module(name)
        except ImportError as error:
            raise Problem(f"{name} did not load ({error}). Run: python -m pip install -r requirements.txt")
    return "all loaded"


def check_settings():
    from dotenv import load_dotenv
    if not Path(".env").exists():
        raise Problem("There is no .env file. Create it with GEMINI_API_KEY and MODEL, as in the README.")
    load_dotenv(ROOT / ".env", override=True)
    for name in ("GEMINI_API_KEY", "MODEL"):
        if not os.environ.get(name):
            raise Problem(f"{name} is missing in the .env file.")
    return "key and model found"


def check_material():
    import sqlite3
    if not Path("data/nios.db").exists():
        raise Problem("The NIOS material is not downloaded. Run: python rag/ingest.py 216, then python rag/embed.py")
    database = sqlite3.connect("data/nios.db")
    counts = dict(database.execute(
        "SELECT collection, count(*) FROM chunks JOIN documents ON documents.id = chunks.document_id GROUP BY collection"
    ).fetchall())
    for collection in ("textbook", "past_paper", "practice"):
        if not counts.get(collection):
            raise Problem(f"There is nothing in {collection}. Run: python rag/ingest.py 216, then python rag/embed.py")
    if database.execute("SELECT count(*) FROM chunks WHERE embedding IS NULL").fetchone()[0]:
        raise Problem("Some chunks have no embedding. Run: python rag/embed.py")
    return ", ".join(f"{count} {collection}" for collection, count in counts.items())


def check_search():
    from search import search
    start = time.time()
    lessons = [chunk["lesson"] for chunk in search("How should I wash a silk saree?", "216", "textbook")]
    if 9 not in lessons:
        raise Problem("Search did not find the silk question in Lesson 9. Check your last change in search.py, chunking.py or embed.py")
    return f"found the right lesson in {time.time() - start:.2f} seconds"


def check_memory():
    if not Path("data/conversation.json").exists():
        return "empty, which is fine"
    try:
        lines = json.loads(Path("data/conversation.json").read_text())
        return f"{len([line['text'] for line in lines])} lines saved"
    except (ValueError, KeyError, TypeError):
        raise Problem("The saved conversation is damaged. Delete data/conversation.json to start fresh.")


def check_gemini():
    from google import genai

    async def ask():
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
        async with client.aio.live.connect(model=os.environ["MODEL"], config={"response_modalities": ["AUDIO"]}) as session:
            await session.send_client_content(turns={"role": "user", "parts": [{"text": "Say hello."}]}, turn_complete=True)
            async for message in session.receive():
                if message.data:
                    return
        raise Problem("Gemini connected but did not speak. Try again in a minute.")

    start = time.time()
    try:
        asyncio.run(asyncio.wait_for(ask(), 30))
    except Problem:
        raise
    except Exception as error:
        text = str(error).lower()
        if "quota" in text:
            raise Problem("The Gemini quota is used up. Wait a few minutes, or check your limits in Google AI Studio.")
        if "api key" in text or "api_key" in text:
            raise Problem("Gemini did not accept the key. Make a new one in Google AI Studio and put it in .env")
        if "not found" in text or "404" in text:
            raise Problem("Gemini does not know this model. Check MODEL in .env")
        if isinstance(error, (OSError, TimeoutError)):
            raise Problem(f"Could not reach Gemini. Check the internet connection. ({type(error).__name__})")
        raise
    return f"spoke after {time.time() - start:.1f} seconds"


def check_page():
    """Start the bot on a free port, see if its page opens, and stop it again"""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    bot = subprocess.Popen([sys.executable, "pipecat_bot/bot.py", "-t", "webrtc", "--port", str(port)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    try:
        start = time.time()
        while time.time() - start < 60 and bot.poll() is None:
            try:
                urllib.request.urlopen(f"http://localhost:{port}/client/", timeout=2)
                return f"opened after {time.time() - start:.1f} seconds"
            except (urllib.error.URLError, OSError):
                time.sleep(0.5)
    finally:
        bot.kill()
        output = bot.communicate()[0].strip().splitlines()
    raise Problem("bot.py did not start. Its last message: " + (output[-1] if output else "none"))


#Each part needs the parts in its list to work first
CHECKS = [
    ("Python", check_python, []),
    ("Libraries", check_libraries, []),
    ("Settings", check_settings, ["Libraries"]),
    ("NIOS material", check_material, []),
    ("Search", check_search, ["Libraries", "NIOS material"]),
    ("Memory", check_memory, []),
    ("Gemini", check_gemini, ["Settings"]),
    ("Bot and page", check_page, ["Settings", "Search"]),
]

if __name__ == "__main__":
    broken = []
    for name, check, needs in CHECKS:
        waiting_for = [need for need in needs if need in broken]
        if waiting_for:
            broken.append(name)
            print(f"SKIPPED  {name:14} fix {waiting_for[0]} first", flush=True)
            continue
        try:
            print(f"OK       {name:14} {check()}", flush=True)
        except Exception as error:
            broken.append(name)
            print(f"FAILED   {name:14} {error if isinstance(error, Problem) else repr(error)[:300]}", flush=True)
    print("\nFix the first FAILED line, then run this again." if broken
          else "\nEverything works. If you still cannot hear or speak, check the browser's microphone permission and the speaker.")
    sys.exit(bool(broken))
