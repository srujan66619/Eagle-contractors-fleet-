#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
jar=${ANDROID_JAR:-$ANDROID_HOME/platforms/android-35/android.jar}
bt=${BUILD_TOOLS:-$ANDROID_HOME/build-tools/35.0.0}
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w"/{gen,dex,classes}
"$bt/aapt2" compile --dir res -o "$w/res.zip"
"$bt/aapt2" link --manifest AndroidManifest.xml -I "$jar" --java "$w/gen" -o "$w/app.apk" "$w/res.zip"
java com.sun.tools.javac.Main -source 8 -target 8 -bootclasspath "$jar:$bt/core-lambda-stubs.jar" -d "$w/classes" $(find src "$w/gen" -name '*.java')
"$bt/d8" --lib "$jar" --min-api 26 --output "$w/dex" $(find "$w/classes" -name '*.class')
(cd "$w/dex" && zip -q "$w/app.apk" classes.dex)
"$bt/zipalign" -f -p 4 "$w/app.apk" "$w/aligned.apk"
out=../downloads/Eagle-Shift-v21.apk
"$bt/apksigner" sign --ks "$KEYSTORE" --ks-key-alias eagle --ks-pass env:KS_PASS --v4-signing-enabled false --out "$out" "$w/aligned.apk"
"$bt/apksigner" verify --verbose "$out"
