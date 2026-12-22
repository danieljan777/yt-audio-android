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
mkdir -p app/src/main/jniLibs/arm64-v8a
unzip -qoj "$T/library.aar" jni/arm64-v8a/libqjs.so -d app/src/main/jniLibs/arm64-v8a
unzip -qoj "$T/ffmpeg.aar" 'jni/arm64-v8a/*' -d app/src/main/jniLibs/arm64-v8a
rm -r "$T"
