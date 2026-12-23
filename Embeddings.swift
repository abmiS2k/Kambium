// Local system assets only. Skip unavailable languages without requesting downloads.
import Foundation
import NaturalLanguage

let german = NLEmbedding.sentenceEmbedding(for: .german)
let english = NLEmbedding.sentenceEmbedding(for: .english)

func encode(_ text: String) -> String {
    let useEnglish = NLLanguageRecognizer.dominantLanguage(for: text) == .english
    guard let model = useEnglish ? english : german else { return "" }
    var vector = [Float](repeating: 0, count: model.dimension)
    var remaining = text[...]
    while !remaining.isEmpty {
        let section = remaining.prefix(360)
        remaining = remaining.dropFirst(section.count)
        if let part = model.vector(for: String(section)), part.count == vector.count {
            for i in vector.indices { vector[i] += Float(part[i]) }
        }
    }
    guard vector.contains(where: { $0 != 0 }) else { return "" }
    let payload = vector.withUnsafeBytes { Data($0).base64EncodedString() }
    return (useEnglish ? "en" : "de") + String(model.revision) + ":" + payload
}
while let line = readLine() {
    autoreleasepool {
        let texts = (try? JSONDecoder().decode([String].self, from: Data(line.utf8))) ?? []
        if let result = try? JSONEncoder().encode(texts.map(encode)) {
            FileHandle.standardOutput.write(result + Data([10]))
        }
    }
}
