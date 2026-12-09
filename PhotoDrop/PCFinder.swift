import Foundation
import Network

/// A PC running the receiver, found on the WiFi network or typed in by hand.
struct PCTarget: Identifiable, Hashable {
    let id: String          // Bonjour name, or "manual"
    let name: String        // what we show in the list
    let host: String        // IPv4 address, e.g. 192.168.1.20
    let port: Int

    var baseURL: URL { URL(string: "http://\(host):\(port)")! }
}

/// Looks for PCs advertising the "_photodrop._tcp" Bonjour service.
@MainActor
final class PCFinder: ObservableObject {
    static let serviceType = "_photodrop._tcp"

    @Published private(set) var found: [PCTarget] = []
    @Published private(set) var isSearching = false

    private var browser: NWBrowser?
    private var resolving: [String: NWConnection] = [:]

    func start() {
        stop()
        found = []
        let params = NWParameters()
        params.includePeerToPeer = false
        let browser = NWBrowser(for: .bonjour(type: Self.serviceType, domain: nil), using: params)
        browser.browseResultsChangedHandler = { [weak self] results, _ in
            Task { @MainActor in self?.handle(results) }
        }
        browser.stateUpdateHandler = { [weak self] state in
            Task { @MainActor in
                switch state {
                case .ready: self?.isSearching = true
                case .failed, .cancelled: self?.isSearching = false
                default: break
                }
            }
        }
        browser.start(queue: .main)
        self.browser = browser
    }

    func stop() {
        browser?.cancel()
        browser = nil
        resolving.values.forEach { $0.cancel() }
        resolving = [:]
        isSearching = false
    }

    private func handle(_ results: Set<NWBrowser.Result>) {
        var names = Set<String>()
        for result in results {
            guard case let .service(name, _, _, _) = result.endpoint else { continue }
            names.insert(name)
            if !found.contains(where: { $0.id == name }) && resolving[name] == nil {
                resolve(name: name, endpoint: result.endpoint)
            }
        }
        // Drop PCs that went away.
        found.removeAll { !names.contains($0.id) }
    }

    /// Bonjour gives us a service name; open a quick connection to learn its IPv4 address and port.
    private func resolve(name: String, endpoint: NWEndpoint) {
        let params = NWParameters.tcp
        if let ip = params.defaultProtocolStack.internetProtocol as? NWProtocolIP.Options {
            ip.version = .v4
        }
        let conn = NWConnection(to: endpoint, using: params)
        resolving[name] = conn
        conn.stateUpdateHandler = { [weak self] state in
            Task { @MainActor in
                guard let self else { return }
                switch state {
                case .ready:
                    if case let .hostPort(host, port)? = conn.currentPath?.remoteEndpoint {
                        var hostString = "\(host)"
                        if let pct = hostString.firstIndex(of: "%") { hostString = String(hostString[..<pct]) }
                        let target = PCTarget(id: name, name: name, host: hostString, port: Int(port.rawValue))
                        if !self.found.contains(where: { $0.id == name }) { self.found.append(target) }
                    }
                    conn.cancel()
                    self.resolving[name] = nil
                case .failed, .cancelled:
                    self.resolving[name] = nil
                default: break
                }
            }
        }
        conn.start(queue: .main)
    }
}
