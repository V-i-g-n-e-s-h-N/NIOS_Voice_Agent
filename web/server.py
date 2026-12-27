from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

app = FastAPI()


@app.get("/")
async def home_page():
    return FileResponse("web/index.html")

@app.get("/mic.js")
async def mic_script():
    return FileResponse("web/mic.js")

@app.websocket("/ws")
async def talk(websocket: WebSocket):
    await websocket.accept()
    total_bytes = 0
    try:
        while True: 
            audio_chunk = await websocket.receive_bytes()   #get the browser's next message
            total_bytes += len(audio_chunk)      
    except WebSocketDisconnect:         
        print(f"Received {(total_bytes * 8)/ (16 * 16000):.1f} seconds of audio")