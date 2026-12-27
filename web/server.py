from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
import asyncio
import os

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from google import genai
from google.genai import types

load_dotenv()
SAMPLE_NOTES = {
    "photosynthesis": "Practice Lesson 7: Photosynthesis is like a kitchen. The leaf is the cook, sunlight is the stove, and glucose is the meal.",
    "gravity": "Practice Lesson 3: Gravity is like an invisible rubber band between any two objects with mass.",
}

def search_nios(topic):
    return SAMPLE_NOTES.get(topic.lower(), "Nothing found in the notes.")

search_nios_tool = {
    "name": "search_nios",
    "description": "Look up a topic in the student's NIOS notes. Use it for every study question.",
    "parameters": {
        "type": "OBJECT",
        "properties": {"topic": {"type": "STRING", "description": "One or two words, such as gravity"}},
        "required": ["topic"],
    },
}

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
config = {
    "response_modalities": ["AUDIO"],
    "input_audio_transcription": {},
    "output_audio_transcription": {},
    "speech_config": {
        "voice_config": {"prebuilt_voice_config": {"voice_name": "Achird"}},
        "language_code": "en-IN",
    },
    "tools": [{"function_declarations": [search_nios_tool]}],
    "system_instruction": "You are a friendly tutor. Keep answers short, and speak slowly. "
    "For study questions, always call search_nios first, answer from its result, and say the lesson number. "
    "If nothing is found, say so.",
}

app = FastAPI()


@app.get("/")
async def home_page():
    return FileResponse("web/index.html")

@app.get("/mic.js")
async def mic_script():
    return FileResponse("web/mic.js")

async def browser_to_gemini(websocket, session):
    while True:
        audio_chunk = await websocket.receive_bytes()          # A: who does the audio come from?
        await session.send_realtime_input(audio=types.Blob(data=audio_chunk, mime_type="audio/pcm;rate=16000"))  # B: who gets it?


async def gemini_to_browser(websocket, session):
    while True:
        async for message in session.receive():
            if message.tool_call:
                for call in message.tool_call.function_calls:
                    note = search_nios(call.args["topic"])
                    await websocket.send_text(f"[search_nios: {call.args['topic']} -> {note}]")
                    await session.send_tool_response(function_responses=[types.FunctionResponse(id=call.id, name=call.name, response={"result": note})])
            if message.data:                           
                await websocket.send_bytes(message.data)          
            content = message.server_content
            if content and content.interrupted:                    
                await websocket.send_text("[interrupted]")             
            content = message.server_content
            if content and content.input_transcription:
                await websocket.send_text(f"you: {content.input_transcription.text}")  
            if content and content.output_transcription:
                await websocket.send_text(f"gemini: {content.output_transcription.text}") 


@app.websocket("/ws")
async def talk(websocket: WebSocket):
    await websocket.accept()
    try:
        async with client.aio.live.connect(model=os.environ["MODEL"], config=config) as session:
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(browser_to_gemini(websocket, session))
                tasks.create_task(gemini_to_browser(websocket, session))
    except* WebSocketDisconnect:
        print("Browser left. Gemini session closed.")