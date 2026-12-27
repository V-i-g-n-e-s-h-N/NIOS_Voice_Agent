import asyncio
import os
import wave

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
config = {
    "response_modalities": ["AUDIO"],
    "output_audio_transcription": {},
    "system_instruction": "You are a friendly tutor. Answer in two short sentences.",
}


async def main():
    async with client.aio.live.connect(model=os.environ["MODEL"], config=config) as session:
        await session.send_realtime_input(text="Why is the sky blue?")

        with wave.open("reply.wav", "wb") as speech_file:
            speech_file.setnchannels(1)     
            speech_file.setsampwidth(2)    
            speech_file.setframerate(24000)

            async for message in session.receive():
                if message.data:
                    speech_file.writeframes(message.data)
                    print("audio chunk:", len(message.data), "bytes")
                content = message.server_content
                if content and content.output_transcription:
                    print("text:", content.output_transcription.text)


asyncio.run(main())