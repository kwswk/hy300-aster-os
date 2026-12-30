#!/bin/sh
# Only the two fec invocations used by avbtool for this product geometry.
set -eu
cd "$1/dumper"
mkdir cmd/asterfec
cat > cmd/asterfec/main.go <<'GO'
package main
import (
 "context"
 "crypto/sha256"
 "encoding/binary"
 "fmt"
 "io"
 "os"
 "strconv"
 "github.com/ssut/payload-dumper-go/internal/fec"
)
func check(err error){ if err!=nil {panic(err)} }
func main(){
 a:=os.Args
 if len(a)==5 && a[1]=="--print-fec-size" && a[3]=="--roots" && a[4]=="2" {
  n,e:=strconv.Atoi(a[2]);check(e)
  fmt.Println(((n+4095)/4096+252)/253*8192+4096)
  return
 }
 if len(a)!=6 || a[1]!="--encode" || a[2]!="--roots" || a[3]!="2" {panic("unsupported fec request")}
 src,e:=os.Open(a[4]);check(e);defer src.Close()
 st,e:=src.Stat();check(e)
 if st.Size()!=315748352 {panic("unexpected product and tree size")}
 out,e:=os.OpenFile(a[5],os.O_CREATE|os.O_TRUNC|os.O_RDWR,0600);check(e)
 p:=fec.Params{DataBlocks:int(st.Size()/4096),Roots:2,BlockSize:4096,BatchRounds:16}
 check(fec.Generate(context.Background(),src,out,0,0,p,4,nil,nil))
 size:=p.Rounds()*8192
 h:=sha256.New()
 _,e=io.CopyN(h,out,int64(size));check(e)
 buf:=make([]byte,4096)
 for _,off:=range []int{0,4096-60}{
  for i,v:=range []uint32{0xfecfecfe,0,60,2,uint32(size)} {binary.LittleEndian.PutUint32(buf[off+i*4:],v)}
  binary.LittleEndian.PutUint64(buf[off+20:],uint64(st.Size()))
  copy(buf[off+28:],h.Sum(nil))
 }
 _,e=out.Write(buf);check(e);check(out.Close())
}
GO
gofmt -w cmd/asterfec/main.go
go build -o ../fec ./cmd/asterfec
