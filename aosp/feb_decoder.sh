#!/bin/sh
# Build the offline decoder in a fresh working directory.
set -eu
mkdir "$1"
cd "$1"
git clone --no-checkout https://github.com/ssut/payload-dumper-go.git dumper
git -C dumper checkout --detach c3a50ba8d784764c06143c1f82971cd81a77f9d6
mkdir -p puff/src
cat > puff/Cargo.toml <<'END'
[package]
name = "puff"
version = "0.1.0"
edition = "2024"

[dependencies]
puffdiff = "=0.1.0"
END
cat > puff/src/main.rs <<'END'
use std::io::{Read, Write};
fn main(){
 let n:usize=std::env::args().nth(1).unwrap().parse().unwrap();
 let mut data=Vec::new();
 std::io::stdin().read_to_end(&mut data).unwrap();
 let out=puffdiff::puffpatch(&data[..n],&data[n..]).unwrap();
 std::io::stdout().write_all(&out).unwrap();
}
END
cargo build --release --manifest-path puff/Cargo.toml
cd dumper
git apply --unidiff-zero <<'PATCH'
diff --git a/payload/operation.go b/payload/operation.go
index 93233ba..09dc3ce 100644
--- a/payload/operation.go
+++ b/payload/operation.go
@@ -3,0 +4 @@ import (
+	"bytes"
@@ -8,0 +10 @@ import (
+	"os/exec"
@@ -40 +42 @@ func (x *partitionExtractor) runOp(opIndex int, op *chromeos_update_engine.Insta
-		chromeos_update_engine.InstallOperation_BROTLI_BSDIFF:
+		chromeos_update_engine.InstallOperation_PUFFDIFF, chromeos_update_engine.InstallOperation_BROTLI_BSDIFF:
@@ -204 +206,12 @@ func (x *partitionExtractor) runBsdiff(op *chromeos_update_engine.InstallOperati
-	newData, err := bspatch.Apply(srcData, patch, dstBytes)
+	var newData []byte
+	if op.GetType() == chromeos_update_engine.InstallOperation_PUFFDIFF {
+		cmd := exec.Command("puff", fmt.Sprint(srcBytes))
+		cmd.Stdin = io.MultiReader(bytes.NewReader(srcData), bytes.NewReader(patch))
+		cmd.Stderr = os.Stderr
+		newData, err = cmd.Output()
+		if err == nil && int64(len(newData)) != dstBytes {
+			return fmt.Errorf("bad puff length")
+		}
+	} else {
+		newData, err = bspatch.Apply(srcData, patch, dstBytes)
+	}
diff --git a/payload/payload.go b/payload/payload.go
index 330b148..567b051 100644
--- a/payload/payload.go
+++ b/payload/payload.go
@@ -169 +169 @@ func operationSupported(t chromeos_update_engine.InstallOperation_Type) bool {
-		chromeos_update_engine.InstallOperation_BROTLI_BSDIFF:
+		chromeos_update_engine.InstallOperation_PUFFDIFF, chromeos_update_engine.InstallOperation_BROTLI_BSDIFF:
PATCH
if [ "$(uname)" = Darwin ]; then
    export CGO_CFLAGS="-I$(brew --prefix xz)/include"
    export CGO_LDFLAGS="-L$(brew --prefix xz)/lib"
fi
go build -o ../extract .
