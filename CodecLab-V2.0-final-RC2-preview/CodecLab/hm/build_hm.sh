#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d HM ]; then git clone --branch HM-16.18 --depth 1 https://vcgit.hhi.fraunhofer.de/jvet/HM.git HM; fi
python3 patch_hm.py HM
make -C HM/build/linux -j2
find HM/bin -type f -name 'TAppDecoder*' -print
