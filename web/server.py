from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse

app = FastAPI()


@app.get("/")
async def home_page():
    return FileResponse("web/index.html")


@app.websocket("/ws")
async def talk(websocket: WebSocket):
    await websocket.accept()
    while True:                          #keep the conversation going
        text = await websocket.receive_text()                #get the browser's next message
        await websocket.send_text("You said:" + text)                       #send back text