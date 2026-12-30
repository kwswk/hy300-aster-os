#!/bin/bash
set -eu
cd "$(dirname "$0")"
export JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home
sdk=$HOME/Library/Android/sdk
export PATH="$JAVA_HOME/bin:$sdk/build-tools/36.0.0:$PATH"
jar=$sdk/platforms/android-37.0/android.jar
w=../../work
zxing=$(find "$HOME/.gradle/caches/modules-2/files-2.1/com.google.zxing/core/3.5.3" -name core-3.5.3.jar | head -1)
mkdir -p "$w/classes"
tmp=$(mktemp -d "$w/build.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/classes"
aapt2 compile --dir res -o "$w/aster-res.zip"
aapt2 link "$w/aster-res.zip" -A assets -I "$jar" --manifest AndroidManifest.xml -o "$w/base.apk"
javac --release 8 -classpath "$jar:$zxing" -d "$tmp/classes" Home.java Direct.java Bridge.java Shell.java Keys.java Picture.java
d8 --min-api 26 --lib "$jar" --output "$w" "$tmp"/classes/local/aster/tv/*.class "$zxing"
zip -jq "$w/base.apk" "$w/classes.dex"
python3 -B ../../aosp/t08_sources.py "$w/base.apk"
zipalign -f 4 "$w/base.apk" "$w/ready.apk"
umask 077
if [ ! -f "$w/key.jks" ]; then
 openssl rand -hex 20 > "$w/pass"
 keytool -genkeypair -alias aster -keystore "$w/key.jks" -storepass:file "$w/pass" -keyalg RSA -validity 10000 -dname CN=Aster
fi
apksigner sign --ks "$w/key.jks" --ks-pass file:"$w/pass" --v4-signing-enabled false --out Aster.apk "$w/ready.apk"
apksigner verify Aster.apk
zipalign -c 4 Aster.apk
cp -R "$tmp/classes/." "$w/classes/"
