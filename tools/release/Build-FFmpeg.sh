#!/usr/bin/env bash
set -euo pipefail
# Run inside Linux with a Windows x64 MinGW cross-compiler and a Linux host compiler.
# Extract the unmodified zlib 1.4 source to ../zlib-1.4.
: "${CC:=x86_64-w64-mingw32-gcc}"
: "${HOST_CC:=gcc}"
make -C ../zlib-1.4 -f win32/Makefile.gcc -j "${JOBS:-6}" \
  CC="$CC" AR=x86_64-w64-mingw32-ar libz.a
./configure \
  --enable-cross-compile --target-os=mingw32 --arch=x86_64 \
  --cross-prefix=x86_64-w64-mingw32- --cc="$CC" --ld="$CC" --host-cc="$HOST_CC" \
  --disable-autodetect --disable-everything --disable-network \
  --disable-doc --disable-debug --disable-ffplay --disable-ffprobe \
  --disable-avdevice --disable-x86asm --disable-asm \
  --disable-gpl --disable-version3 --disable-nonfree \
  --enable-static --disable-shared --enable-zlib \
  --enable-protocol=file,pipe --enable-demuxer=h264 --enable-parser=h264 \
  --enable-decoder=h264 --enable-encoder=png,rawvideo \
  --enable-muxer=image2,image2pipe,rawvideo \
  --enable-filter=fps,scale,pad,format,null,setsar \
  --extra-cflags="-static-libgcc -I../zlib-1.4" \
  --extra-ldflags="-static-libgcc -L../zlib-1.4"
make -j "${JOBS:-6}"
