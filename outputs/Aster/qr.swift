import AppKit
import CoreImage
let data = try Data(contentsOf: URL(fileURLWithPath:CommandLine.arguments[1]))
let f = CIFilter(name:"CIQRCodeGenerator")!
f.setValue(data,forKey:"inputMessage")
let qr = f.outputImage!
let size = qr.extent.insetBy(dx:-5,dy:-5)
let img = qr.composited(over:CIImage(color:.white)).cropped(to:size).transformed(by:CGAffineTransform(scaleX:12,y:12))
let rep = NSBitmapImageRep(cgImage:CIContext().createCGImage(img,from:img.extent)!)
try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[2]))
