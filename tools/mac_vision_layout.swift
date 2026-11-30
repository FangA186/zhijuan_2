// Local Vision candidates only. Bounding boxes use normalized bottom-left coordinates.
import Foundation
import CoreImage
import Vision
import ImageIO

if CommandLine.arguments.count == 12 && CommandLine.arguments[1] == "--rectify" {
    let input = URL(fileURLWithPath: CommandLine.arguments[2])
    let outputURL = URL(fileURLWithPath: CommandLine.arguments[3])
    let source = CIImage(contentsOf: input)!
    let keys = ["inputTopLeft", "inputTopRight", "inputBottomRight", "inputBottomLeft"]
    let values = stride(from: 4, to: 12, by: 2).map { index in
        CIVector(x: Double(CommandLine.arguments[index])! * source.extent.width,
                 y: Double(CommandLine.arguments[index+1])! * source.extent.height)
    }
    let filter = CIFilter(name: "CIPerspectiveCorrection")!
    filter.setValue(source, forKey: kCIInputImageKey)
    for (key, value) in zip(keys, values) { filter.setValue(value, forKey: key) }
    guard let corrected = filter.outputImage,
          let cgImage = CIContext().createCGImage(corrected, from: corrected.extent) else { exit(3) }
    let destination = CGImageDestinationCreateWithURL(outputURL as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(destination, cgImage, nil)
    if !CGImageDestinationFinalize(destination) { exit(4) }
    exit(0)
}

let choiceLabels = CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--letters"
let singleOrientation = CommandLine.arguments.count == 3 && ["--single", "--letters"].contains(CommandLine.arguments[1])
let inputURL = URL(fileURLWithPath: CommandLine.arguments[singleOrientation ? 2 : 1])
let scanImage = CIImage(contentsOf: inputURL)!
let angles: [CGImagePropertyOrientation] = singleOrientation ? [.up] : [.up, .right, .down, .left]
var outputs: [[String: Any]] = []
for (index, angle) in angles.enumerated() {
    let handler = VNImageRequestHandler(url: inputURL, orientation: angle, options: [:])
    let ocr = VNRecognizeTextRequest()
    ocr.revision = VNRecognizeTextRequestRevision3
    ocr.recognitionLevel = .accurate
    ocr.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
    ocr.automaticallyDetectsLanguage = false
    ocr.usesLanguageCorrection = !choiceLabels
    if choiceLabels {
        ocr.recognitionLanguages = ["en-US"]
        ocr.customWords = ["A", "B", "C", "D", "a", "b", "c", "d"]
        ocr.minimumTextHeight = 0.01
    }
    let rectangles = VNDetectRectanglesRequest()
    rectangles.minimumConfidence = 0.35
    rectangles.minimumSize = 0.15
    rectangles.maximumObservations = 12
    rectangles.quadratureTolerance = 25
    try handler.perform([ocr, rectangles])
    let textRows = (ocr.results ?? []).compactMap { row -> [String: Any]? in
        guard let candidate = row.topCandidates(1).first else { return nil }
        var letters: [[String: Any]] = []
        for index in candidate.string.indices {
            let char = String(candidate.string[index])
            if !["A", "B", "C", "D", "a", "b", "c", "d"].contains(char) { continue }
            let end = candidate.string.index(after: index)
            if let observation = try? candidate.boundingBox(for: index..<end) {
                let box = observation.boundingBox
                letters.append(["text": char, "bbox": [box.minX, box.minY, box.width, box.height]])
            }
        }
        return ["text": candidate.string, "confidence": candidate.confidence, "choice_letters": letters,
                "bbox": [row.boundingBox.minX, row.boundingBox.minY,
                         row.boundingBox.width, row.boundingBox.height]]
    }
    let quads = (rectangles.results ?? []).map { row in
        ["confidence": row.confidence, "corners": [row.topLeft, row.topRight, row.bottomRight, row.bottomLeft]
            .map { [$0.x, $0.y] }] as [String: Any]
    }
    outputs.append(["rotation": index * 90, "text": textRows, "rectangles": quads])
}
let result: [String: Any] = ["width": scanImage.extent.width, "height": scanImage.extent.height,
                             "orientations": outputs]
let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
