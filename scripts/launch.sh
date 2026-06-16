#!/bin/bash
source ~/Desktop/Claude_Corner/speech-to-text/venv/bin/activate
python ~/Desktop/Claude_Corner/speech-to-text/src/app.py 2>>/tmp/stt.log
