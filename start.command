#!/bin/bash
#Double click this file to start the tutor. To stop it, press Ctrl+C or close this window
cd "$(dirname "$0")"
PAGE=http://localhost:7860/client/

#If the tutor is already running, only open the page
if curl -s -o /dev/null "$PAGE"; then
    open "$PAGE"
    exit
fi

#Wait in the background until the bot is ready (up to 60 seconds), then open the page
(for i in {1..120}; do
    curl -s -o /dev/null "$PAGE" && open "$PAGE" && break
    sleep 0.5
done) &

exec nios_gemini/bin/python pipecat_bot/bot.py -t webrtc
