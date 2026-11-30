// Local, reproducible Chinese-first OCR. No network or model provider is used.
import Foundation
import Vision

func recognize(_ filename: String) throws -> String {
    let request = VNRecognizeTextRequest()
    request.revision = VNRecognizeTextRequestRevision3
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
    request.automaticallyDetectsLanguage = false
    request.usesLanguageCorrection = true
    let supported = try request.supportedRecognitionLanguages()
    guard supported.contains("zh-Hans") else {
        throw NSError(domain: "ZhijuanOCR", code: 1)
    }
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: filename), options: [:])
    try handler.perform([request])
    return (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}

guard CommandLine.arguments.count == 2 else {
    FileHandle.standardError.write(Data("Expected one local image path\n".utf8))
    exit(2)
}
do {
    print(try recognize(CommandLine.arguments[1]))
} catch {
    FileHandle.standardError.write(Data("Local Chinese OCR failed\n".utf8))
    exit(1)
}
