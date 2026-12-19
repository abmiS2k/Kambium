import Foundation
import Vision

// One isolated annotation layer per invocation. No network or temporary files.
let data = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
do {
    if #available(macOS 12.0, *) {
        let supported = try request.supportedRecognitionLanguages()
        let languages = ["de-DE", "en-US"].filter { supported.contains($0) }
        if !languages.isEmpty { request.recognitionLanguages = languages }
    }
    try VNImageRequestHandler(data: data, options: [:]).perform([request])
    for result in request.results ?? [] {
        if let line = result.topCandidates(1).first { print(line.string) }
    }
} catch {
    exit(1)
}
