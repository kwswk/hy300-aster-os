#!/bin/bash
set -eu
export PATH=/opt/homebrew/opt/openjdk@25/bin:$PATH
mkdir -p work/robo
lib="$HOME/.gradle/caches/modules-2/files-2.1"
cp=work/classes:work/robo:$HOME/Library/Android/sdk/platforms/android-37.0/android.jar:$(find "$lib" -name '*.jar' | grep -E '/(org.robolectric|com.google.guava|com.google.errorprone|com.google.code.findbugs|org.ow2.asm|org.bouncycastle|javax.inject|javax.annotation|org.conscrypt|org.hamcrest|org.jetbrains.kotlin/kotlin-stdlib|com.google.zxing|junit|org.apache.commons|com.google.auto.value|com.almworks.sqlite4java|org.jspecify|org.yaml|org.jetbrains/annotations|com.ibm.icu|com.google.protobuf|org.checkerframework)/' | grep -v "1.79.jar" | sort -r | paste -sd: -):$(find "$HOME/.gradle/caches/9.5.0/transforms" -name 'monitor-*-runtime.jar' -o -name 'espresso-idling-resource-*-runtime.jar' | paste -sd: -)
javac --release 17 -cp "$cp" -d work/robo work/RowTest.java
java -Drobolectric.offline=true -Drobolectric.dependency.dir="$PWD/work/robosdk" -cp "$cp" org.junit.runner.JUnitCore local.aster.tv.RowTest
