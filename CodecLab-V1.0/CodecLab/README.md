# CodecLab V1.0
Windows: install Python 3.11+ and FFmpeg (ffmpeg and ffprobe on PATH, or place both exe files in tools/). In PowerShell:

    py -m pip install -r requirements.txt
    py main.py

Open raw Annex B HEVC. Header trace and NAL list are independent views; trace can include repeated parameter sets from extradata. RBSP bit positions are FFmpeg trace positions, not absolute file offsets. Frame list is display order, not NAL order. Frame packet size is not bitrate without timing. Preview is converted to display RGB by FFmpeg, not a bit-exact YUV viewer. No CTU/CU, POC derivation, QP derivation, CSV export or HM integration yet. Analysis loads the file and trace into memory; use short test streams first. FFmpeg and Qt are not bundled.
