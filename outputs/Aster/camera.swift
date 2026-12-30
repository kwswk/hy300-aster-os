import Foundation
import AVFoundation
import AppKit
import CoreImage
let cameras=AVCaptureDevice.DiscoverySession(deviceTypes:[.builtInWideAngleCamera],mediaType:.video,position:.unspecified).devices
for c in cameras {print(c.localizedName)}
guard let device=cameras.first else{print("No built-in camera");exit(1)}
let sem=DispatchSemaphore(value:0)
AVCaptureDevice.requestAccess(for:.video){ ok in if ok {sem.signal()}else{print("Camera access denied");exit(2)} }
guard sem.wait(timeout:.now()+45) == .success else{print("Waiting for camera permission");exit(3)}
class Frame:NSObject,AVCaptureVideoDataOutputSampleBufferDelegate{
 var count=0
 func captureOutput(_ output:AVCaptureOutput,didOutput buffer:CMSampleBuffer,from connection:AVCaptureConnection){
 count+=1
 guard count==26,let px=CMSampleBufferGetImageBuffer(buffer) else{return}
 let img=CIImage(cvPixelBuffer:px)
 let rep=NSBitmapImageRep(cgImage:CIContext().createCGImage(img,from:img.extent)!)
 do{try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]));sem.signal()}catch{print(error);exit(4)}
 }
}
let session=AVCaptureSession()
session.sessionPreset = .hd1280x720
session.addInput(try AVCaptureDeviceInput(device:device))
let f=Frame(),o=AVCaptureVideoDataOutput()
o.setSampleBufferDelegate(f,queue:DispatchQueue(label:"grid"))
session.addOutput(o)
session.startRunning()
let result=sem.wait(timeout:.now()+10)
session.stopRunning()
if result != .success {print("No frame");exit(5)}
