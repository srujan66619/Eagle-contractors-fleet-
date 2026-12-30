#!/usr/bin/env bash
set -euo pipefail
pkg=in.eaglecontractors.shift
adb install downloads/Eagle-Shift-v22.apk
adb install -r downloads/Eagle-Shift-v23.apk
adb shell am start -W -n "$pkg/.MainActivity"
sleep 3
adb shell uiautomator dump /sdcard/window.xml
adb shell cat /sdcard/window.xml | grep 'Connect your office'
adb shell dumpsys package "$pkg" | grep 'versionCode=3 '
adb uninstall "$pkg"
# Build a temporary self-instrumented package with the same app code.
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
cp -r android "$w/"
mkdir "$w/downloads"
cd "$w"
cp android/test/Probe.java android/src/
sed -i '/<application /i\ <instrumentation android:name=".Probe" android:targetPackage="in.eaglecontractors.shift"/>' android/AndroidManifest.xml
export KEYSTORE="$w/ci.jks" KS_PASS=$(openssl rand -hex 20)
keytool -genkeypair -keystore "$KEYSTORE" -alias eagle -keyalg RSA -validity 2 -storepass:env KS_PASS -dname CN=CI
bash android/build.sh
adb install -g downloads/Eagle-Shift-v23.apk
adb shell am instrument -w "$pkg/.Probe" | tee result
grep -q EAGLE_PASS result || { adb logcat -d -s AndroidRuntime:E; exit 1; }
