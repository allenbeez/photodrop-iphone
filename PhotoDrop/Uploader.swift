import Foundation

/// Sends picked files to the PC one at a time over plain HTTP on the local network.
/// Protocol (see PROTOCOL.md): POST /upload, raw file bytes as the body,
/// filename in the X-Filename header (percent-encoded).
@MainActor
final class Uploader: ObservableObject {
    @Published var total = 0
    @Published var done = 0
    @Published var failed: [String] = []
    @Published var isRunning = false
    @Published var lastMessage = ""

    private let session: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 60
        config.timeoutIntervalForResource = 60 * 30   // big videos can take a while
        return URLSession(configuration: config)
    }()

    /// Quick check that the PC app is really there. Returns the PC's display name.
    func ping(_ target: PCTarget) async -> String? {
        var req = URLRequest(url: target.baseURL.appendingPathComponent("ping"))
        req.timeoutInterval = 5
        guard let (data, resp) = try? await session.data(for: req),
              (resp as? HTTPURLResponse)?.statusCode == 200 else { return nil }
        let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        return (json?["name"] as? String) ?? target.host
    }

    func send(_ files: [PickedFile], to target: PCTarget) async {
        guard !files.isEmpty else { return }
        isRunning = true
        total = files.count
        done = 0
        failed = []
        lastMessage = "Sending to \(target.name)…"

        for file in files {
            var req = URLRequest(url: target.baseURL.appendingPathComponent("upload"))
            req.httpMethod = "POST"
            req.setValue(file.contentType, forHTTPHeaderField: "Content-Type")
            let encodedName = file.filename.addingPercentEncoding(withAllowedCharacters: .alphanumerics.union(.init(charactersIn: "-_.~"))) ?? file.filename
            req.setValue(encodedName, forHTTPHeaderField: "X-Filename")
            do {
                let (_, resp) = try await session.upload(for: req, fromFile: file.url)
                if (resp as? HTTPURLResponse)?.statusCode == 200 {
                    done += 1
                } else {
                    failed.append(file.filename)
                }
            } catch {
                failed.append(file.filename)
            }
            try? FileManager.default.removeItem(at: file.url)
        }

        isRunning = false
        lastMessage = failed.isEmpty
            ? "Sent \(done) of \(total) to \(target.name)."
            : "Sent \(done) of \(total). \(failed.count) failed: \(failed.prefix(3).joined(separator: ", "))"
    }
}
