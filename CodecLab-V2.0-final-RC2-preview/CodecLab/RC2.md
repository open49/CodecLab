# CodecLab V2.0-final RC2 preview
Windows: copy the existing Beta/RC1 instrumented TAppDecoder.exe into tools. No HM patch or rebuild is required for this preview. Run `python main.py`. Existing build_exe.bat remains available; copy static ffmpeg.exe and ffprobe.exe into tools before packaging.

New: select Slice, Tile or WPP from the overlay dropdown. Labels show slice **segment** index, tile ID, or tile-local WPP row index. WPP is header-derived row geometry, not a runtime hardware scheduling trace. Slice segment mapping uses tile-scan order, not raster order. Dependent segments are identified separately. Click a CTU to inspect its metadata. Missing or inconsistent headers disable topology instead of inventing data.

Native pixel: click an image pixel then press Pixel. The selected displayed luma coordinate is used to decode one raw frame using its native planar pixel format. Y/Cb/Cr values are decimal and hexadecimal; chroma coordinates are subsampled. No RGB conversion. Supported planar YUV420/422/444 8/10/12-bit LE; other formats rejected. Tested with 8/10-bit 420 only. Each request decodes the frame again. Ctrl+O opens, Ctrl+S saves session, Ctrl+Left/Right navigates.

Not yet implemented: chroma TU/CBF/transform skip, angular arrows, multiple sequences/POC reset mapping, dockable panels, performance optimization. Existing HM mapping rejects repeated POC; this is deliberate. No new C++ instrumentation is shipped. GUI and Windows EXE not tested in build environment (PySide6 unavailable). Tile-scan tested with synthetic parameter sets; actual tiled bitstreams still require validation. Not a stable release yet.

Run `python -m unittest discover -s tests -v`.
