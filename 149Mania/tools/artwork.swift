// Original vector artwork for the Mac theme. Drawn locally at build time.
// Coordinates are in the theme's 1280 x 720 design space, with y going down.
import AppKit

let output = URL(fileURLWithPath: CommandLine.arguments[1])
func paint(_ name: String, _ w: Int, _ h: Int, _ scale: CGFloat, _ draw: (CGContext) -> Void) throws {
    let image = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(CGFloat(w)*scale),
        pixelsHigh: Int(CGFloat(h)*scale), bitsPerSample: 8, samplesPerPixel: 4,
        hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let g = NSGraphicsContext(bitmapImageRep: image)!.cgContext
    g.clear(CGRect(x:0,y:0,width:image.pixelsWide,height:image.pixelsHigh))
    g.translateBy(x:0,y:CGFloat(image.pixelsHigh))
    g.scaleBy(x:scale,y:-scale)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext:g, flipped:true)
    draw(g)
    NSGraphicsContext.restoreGraphicsState()
    try image.representation(using:.png, properties:[:])!.write(to:output.appendingPathComponent(name+".png"))
}

func ink(_ rgb: Int, _ alpha: CGFloat = 1) -> NSColor {
    NSColor(deviceRed: CGFloat(rgb>>16)/255, green: CGFloat((rgb>>8)&255)/255,
            blue: CGFloat(rgb&255)/255, alpha:alpha)
}
// Every arrow uses this path, from the controller to the moving notes.
let arrow = CGMutablePath()
arrow.move(to:CGPoint(x:32,y:1))
for (x,y) in [(63,30),(52,41),(40,29),(40,62),(24,62),(24,29),(12,41),(1,30)] {
    arrow.addLine(to:CGPoint(x:x,y:y))
}
arrow.closeSubpath()
try paint("arrow",64,64,3) { g in
    g.setFillColor(ink(0xffffff).cgColor)
    g.addPath(arrow)
    g.fillPath()
}
try paint("receptor",64,64,3) { g in
    g.addPath(arrow)
    g.clip()
    g.addPath(arrow)
    g.setStrokeColor(ink(0xffffff).cgColor)
    g.setLineWidth(7)
    g.strokePath()
}

// StepMania renders bitmap text. Lay out two weights of the wordmark's
// family on its standard [main] grid, including tabular numerals for clocks.
func atlas(_ name: String, _ face: String) throws {
    let font = NSFont(name:face,size:80) ?? NSFont.boldSystemFont(ofSize:80)
    let cell = 128
    let baseline = 92
    var ini = """
    [common]
    Baseline=\(baseline)
    Top=\(baseline-Int(font.capHeight.rounded()))
    LineSpacing=96
    DrawExtraPixelsLeft=10
    DrawExtraPixelsRight=10
    AdvanceExtraPixels=0

    [main]
    Range Unicode #20-7E=0

    """
    try paint(name+" [main] 12x8",12*cell,8*cell,1) { _ in
        for i in 0..<95 {
            let char = NSAttributedString(string:String(UnicodeScalar(i+32)!),attributes:[
                .font:font, .foregroundColor:NSColor.white])
            let width = char.size().width
            let advance = (16...25).contains(i) ? 50 : Int(width.rounded())
            ini += "\(i)=\(advance)\n"
            char.draw(at:CGPoint(x:CGFloat((i%12)*cell+cell/2)-width/2,
                                 y:CGFloat((i/12)*cell+baseline)-font.ascender))
        }
    }
    try ini.write(to:output.appendingPathComponent(name+".ini"),atomically:true,encoding:.utf8)
}
try atlas("_ddr text","AvenirNext-DemiBold")
try atlas("_ddr display","AvenirNext-BoldItalic")
func wordmark() {
    let font = NSFont(name:"AvenirNext-HeavyItalic", size:117) ?? NSFont.boldSystemFont(ofSize:110)
    let word = NSMutableAttributedString(string:"DDRobots", attributes:[
        .font:font, .kern:-4.0, .foregroundColor:ink(0xfffbef)])
    word.addAttribute(.foregroundColor,value:ink(0xeec36b),range:NSRange(location:2,length:6))
    let size = word.size()
    word.draw(at:CGPoint(x:(620-size.width)/2,y:(140-size.height)/2))
}
try paint("wordmark",620,140,3) { _ in wordmark() }
try paint("splash",468,150,1) { g in
    g.setFillColor(ink(0x091d31).cgColor)
    g.fill(CGRect(x:0,y:0,width:468,height:150))
    g.translateBy(x:79,y:40)
    g.scaleBy(x:0.5,y:0.5)
    wordmark()
}
