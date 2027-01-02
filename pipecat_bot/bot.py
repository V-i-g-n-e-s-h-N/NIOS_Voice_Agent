import os
import signal
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.runner.utils import create_transport
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.turns.user_mute import AlwaysUserMuteStrategy
from pipecat.workers.runner import WorkerRunner

from memory import first_message, load_conversation, save_line

#The search code is in the rag folder, so tell Python to look there too
sys.path.insert(0, str(Path(__file__).parent.parent / "rag"))
from search import search

load_dotenv()

SUBJECT = "216"  #Home Science
#How the tutor should behave. Edit prompt.txt to change its answers
PROMPT = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8")
#With laptop speakers the bot hears its own voice, interrupts itself and replies to itself. So the mic is ignored while it speaks
#With headphones this is not needed. Add HEADPHONES=yes to .env to be able to interrupt it
HEADPHONES = os.environ.get("HEADPHONES", "").lower() == "yes"


async def send_chunks(params, question, collection):
    """Search one collection and give the best 10 chunks to Gemini"""
    chunks = search(question, SUBJECT, collection)
    #Skip the empty columns, so that Gemini has less to read
    chunks = [{key: value for key, value in chunk.items() if value is not None} for chunk in chunks]
    await params.result_callback({"chunks": chunks})


#Gemini reads the docstrings below to decide which search to use
async def search_textbook(params: FunctionCallParams, question: str):
    """Search the NIOS textbook. Use it to explain or answer any study question.

    Args:
        question: What to look for, as a full question.
    """
    await send_chunks(params, question, "textbook")


async def search_past_papers(params: FunctionCallParams, question: str):
    """Search previous years' exam papers. Use it when the student asks what came in the exam. Papers have no answers.

    Args:
        question: The topic to look for.
    """
    await send_chunks(params, question, "past_paper")


async def search_practice(params: FunctionCallParams, question: str):
    """Search worksheets, exercises and the sample paper. Use it when the student wants to practise or be tested.

    Args:
        question: The topic to look for.
    """
    await send_chunks(params, question, "practice")


def stop_now(*_):
    """Ctrl+C: stop the whole program immediately, so nothing more can be heard or sent"""
    print("\nStopped. Nothing is being recorded or sent.", flush=True)
    os._exit(0)


async def bot(runner_args):
    #Without this, Ctrl+C waits for the browser to disconnect, and the bot keeps listening until then
    signal.signal(signal.SIGINT, stop_now)

    #Show only problems in the terminal. Printing every message slows down a Windows laptop, and also shows what you said
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    transport = await create_transport(runner_args)
    llm = GeminiLiveLLMService(
        api_key=os.environ["GEMINI_API_KEY"],
        settings=GeminiLiveLLMService.Settings(
            model=os.environ["MODEL"],
            voice="Achird",
            language="en-IN",
            system_instruction=PROMPT,
            #Gemini can hold 131,072 tokens. At 120,000 the oldest half is dropped, which leaves space for the next search and answer
            context_window_compression={"enabled": True, "trigger_tokens": 120000},
        ),
    )
    context = LLMContext(tools=[search_textbook, search_past_papers, search_practice])
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(user_mute_strategies=[] if HEADPHONES else [AlwaysUserMuteStrategy()]),
    )

    pipeline = Pipeline([
        transport.input(),
        user_aggregator,
        llm,
        transport.output(),
        assistant_aggregator,
    ])

    worker = PipelineWorker(pipeline)
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    #Save each line after it is spoken, for the next session
    conversation = load_conversation()

    @user_aggregator.event_handler("on_user_turn_message_added")
    async def on_user_turn_message_added(aggregator, message):
        save_line(conversation, "Student", message.content)

    @assistant_aggregator.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message):
        if message.content:
            save_line(conversation, "Tutor", message.content)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        #If there is a past conversation, this gives it to Gemini before starting
        context.add_message({"role": "user", "content": first_message(conversation)})
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await runner.cancel()

    await runner.run()


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
