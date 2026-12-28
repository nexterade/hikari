#!/usr/bin/env bash
# Build the APK with the distro's Android tools (no Gradle, no downloads).
# Ubuntu: apt install aapt apksigner zipalign android-sdk-platform-23 dalvik-exchange openjdk-17-jdk-headless
# Signing: set KEYSTORE (file) and KEYSTORE_PASSWORD (alias "hikari"); otherwise a throwaway debug key is used.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(tr -d '[:space:]' < VERSION)
IFS=. read -r MAJOR MINOR PATCH <<< "${VERSION%%-*}"
CODE=$((MAJOR * 10000 + MINOR * 100 + PATCH))
JAR=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
OUT=build/apk
rm -rf "$OUT" && mkdir -p "$OUT/classes" "$OUT/assets/py/hikari" dist
(cd src/hikari && find . -type f \( -name '*.py' -o -path './gui/web/*' \) -print0 | xargs -0 -I{} cp --parents {} "../../$OUT/assets/py/hikari/")
printf '%s\n' "$VERSION" > "$OUT/assets/py/hikari/BUILD_VERSION"
javac -nowarn --release 8 -classpath "$JAR" -d "$OUT/classes" android/src/io/github/nexterade/hikarigit/*.java
dalvik-exchange --dex --min-sdk-version=24 --output="$OUT/classes.dex" "$OUT/classes"
aapt package -f -M android/AndroidManifest.xml -S android/res -A "$OUT/assets" -I "$JAR" \
  --min-sdk-version 24 --target-sdk-version 34 --version-code "$CODE" --version-name "$VERSION" -F "$OUT/unsigned.apk"
(cd "$OUT" && aapt add unsigned.apk classes.dex > /dev/null)
zipalign -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
if [ -z "${KEYSTORE:-}" ]; then
  echo "warning: no KEYSTORE set; signing with a throwaway debug key (updates need an uninstall)"
  KEYSTORE=$OUT/debug.keystore KEYSTORE_PASSWORD=android
  keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android -alias hikari \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=HIKARI debug" 2>/dev/null
fi
export KEYSTORE_PASSWORD
apksigner sign --ks "$KEYSTORE" --ks-key-alias hikari --ks-pass env:KEYSTORE_PASSWORD \
  --out "dist/hikari-git-v$VERSION.apk" "$OUT/aligned.apk"
rm -f "dist/hikari-git-v$VERSION.apk.idsig"
echo "built dist/hikari-git-v$VERSION.apk"
