import os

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

load_dotenv()

SAMPLE_NOTES = {
    "photosynthesis": "Practice Lesson 7: Photosynthesis is like a kitchen. The leaf is the cook, sunlight is the stove, and glucose is the meal.",
    "gravity": "Practice Lesson 3: Gravity is like an invisible rubber band between any two objects with mass.",
}


async def search_nios(params: FunctionCallParams, topic: str):
    """Look up a topic in the student's NIOS notes. Use it for every study question.

    Args:
        topic: One or two words, such as gravity.
    """
    note = SAMPLE_NOTES.get(topic.lower(), "Nothing found in the notes.")
    await params.result_callback({"result": note})


async def bot(runner_args):
    transport = await create_transport(runner_args)
    llm = GeminiLiveLLMService(
        api_key=os.environ["GEMINI_API_KEY"],
        settings=GeminiLiveLLMService.Settings(
            model=os.environ["MODEL"],
            voice="Achird",
            language="en-IN",
            system_instruction="You are a friendly tutor. Keep answers short, and speak slowly. "
            "For study questions, always call search_nios first, answer from its result, and say the lesson number. "
            "If nothing is found, say so.",
        ),
    )
    context = LLMContext(tools=[search_nios])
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

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        context.add_message({"role": "user", "content": "Greet me in one short sentence."})
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await runner.cancel()

    await runner.run()


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()