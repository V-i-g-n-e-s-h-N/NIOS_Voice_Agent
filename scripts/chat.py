import asyncio
import os
import signal
import time

import sounddevice as sd
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
config = {
    "response_modalities": ["AUDIO"],
    "input_audio_transcription": {},
    "output_audio_transcription": {},
    "speech_config": {
        "voice_config": {"prebuilt_voice_config": {"voice_name": "Achird"}},
        "language_code": "en-IN",
    },
    "system_instruction": "You are a friendly tutor. Keep answers short, and speak slowly.",
}


mic_muted_until = 0  # the mic is muted while Gemini's voice is playing


async def send_mic(session, mic):
    while True:
        mic_chunk, _ = await asyncio.to_thread(mic.read, 1600)  #0.1 s at 16 kHz
        if time.monotonic() < mic_muted_until:
            mic_chunk = bytes(3200)  # 0.1 s of silence, so Gemini cannot hear itself
        await session.send_realtime_input(audio=types.Blob(data=bytes(mic_chunk), mime_type="audio/pcm;rate=16000"))


async def receive_reply(session, speech_queue):
    while True:
        async for message in session.receive():
            if message.data:
                speech_queue.put_nowait(message.data)
            content = message.server_content
            if content and content.interrupted:
                while not speech_queue.empty():
                    speech_queue.get_nowait()
                print("[interrupted]")
            if content and content.interim_input_transcription:
                print("you (so far):", content.interim_input_transcription.text)
            if content and content.input_transcription:
                print("you:", content.input_transcription.text)
            if content and content.output_transcription:
                print("gemini:", content.output_transcription.text)
            if content and content.generation_complete:
                print("[generation complete]")
            if content and content.turn_complete:
                print("[turn complete]")
            if content and content.waiting_for_input:
                print("[waiting for input]")


async def play_reply(speaker, speech_queue):
    global mic_muted_until
    while True:
        speech_chunk = await speech_queue.get()
        chunk_seconds = len(speech_chunk) / 48000  # 24,000 samples x 2 bytes = 1 s
        mic_muted_until = time.monotonic() + chunk_seconds + 0.5  # 0.5 s for the echo to fade
        await asyncio.to_thread(speaker.write, speech_chunk)


async def main():
    speech_queue = asyncio.Queue()
    with (
        sd.RawInputStream(samplerate=16000, channels=1, dtype="int16") as mic,
        sd.RawOutputStream(samplerate=24000, channels=1, dtype="int16") as speaker,
    ):
        async with client.aio.live.connect(model=os.environ["MODEL"], config=config) as session:
            print("Connected. Start talking. Press Ctrl+C to stop.")
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(send_mic(session, mic))
                tasks.create_task(receive_reply(session, speech_queue))
                tasks.create_task(play_reply(speaker, speech_queue))


def stop_now(signal_number, frame):
    os.write(1, b"\nStopped. Mic off, disconnected from Gemini.\n")
    os._exit(0)  # end the whole program at once, without waiting for anything


signal.signal(signal.SIGINT, stop_now)  # Ctrl+C sends SIGINT
asyncio.run(main())