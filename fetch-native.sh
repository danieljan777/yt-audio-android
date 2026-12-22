#!/bin/sh
# ffmpeg i QuickJS dla ARM64 z paczek youtubedl-android (GPL-3.0); nie trafiają do gita
set -eu
cd "$(dirname "$0")"
M=https://repo1.maven.org/maven2/io/github/junkfood02/youtubedl-android
T=$(mktemp -d)
for a in library ffmpeg; do
    curl -sfL -o "$T/$a.aar" "$M/$a/0.18.1/$a-0.18.1.aar"
    echo "$(curl -sfL "$M/$a/0.18.1/$a-0.18.1.aar.sha1")  $T/$a.aar" | sha1sum -c --quiet
done
for abi in arm64-v8a x86_64; do
    mkdir -p "app/src/main/jniLibs/$abi"
    unzip -qoj "$T/library.aar" "jni/$abi/libqjs.so" -d "app/src/main/jniLibs/$abi"
    unzip -qoj "$T/ffmpeg.aar" "jni/$abi/*" -d "app/src/main/jniLibs/$abi"
    python3 ffmpeg-deps.py "$T/library.aar" "$abi" "app/src/main/jniLibs/$abi/libffmpegdeps.zip.so"
done
rm -r "$T"
