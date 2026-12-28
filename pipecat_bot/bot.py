import os
import signal
import sys
from pathlib import Path

from dotenv import load_dotenv
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.runner.utils import create_transport
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.workers.runner import WorkerRunner

from memory import first_message, load_conversation, save_line

#The search code is in the rag folder, so tell Python to look there too
sys.path.insert(0, str(Path(__file__).parent.parent / "rag"))
from search import search

load_dotenv()

SUBJECT = "216"  #Home Science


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

    transport = await create_transport(runner_args)
    llm = GeminiLiveLLMService(
        api_key=os.environ["GEMINI_API_KEY"],
        settings=GeminiLiveLLMService.Settings(
            model=os.environ["MODEL"],
            voice="Achird",
            language="en-IN",
            system_instruction="You are a friendly NIOS Class 10 Home Science tutor. Speak English. Keep answers short, and speak slowly. "
            "You do not know any facts yourself, so never answer a study or health question from memory. "
            "Call search_textbook for every new question, even an easy one, before you say anything about it. "
            "Answer only from its chunks, and say the lesson number. "
            "For exam questions, call search_past_papers and say the month and year of the paper. "
            "To test the student, call search_practice, ask one question, and wait for their answer before you give yours. "
            "Past papers have no answers, so use search_textbook to answer them. "
            "The searches always return something. If the chunks do not answer the question, say it is not in the NIOS material.",
            #Gemini can hold 131,072 tokens. At 120,000 the oldest half is dropped, which leaves space for the next search and answer
            context_window_compression={"enabled": True, "trigger_tokens": 120000},
        ),
    )
    context = LLMContext(tools=[search_textbook, search_past_papers, search_practice])
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(context)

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
