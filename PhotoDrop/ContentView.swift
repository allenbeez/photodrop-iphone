import SwiftUI
import UIKit

struct ContentView: View {
    @StateObject private var finder = PCFinder()
    @StateObject private var uploader = Uploader()

    @AppStorage("sendOriginals") private var sendOriginals = true
    @AppStorage("manualHost") private var manualHost = ""
    @AppStorage("manualPort") private var manualPort = "8765"

    @State private var selected: PCTarget?
    @State private var showPicker = false
    @State private var pingResult = ""

    private var manualTarget: PCTarget? {
        let host = manualHost.trimmingCharacters(in: .whitespaces)
        guard !host.isEmpty, let port = Int(manualPort) else { return nil }
        return PCTarget(id: "manual", name: host, host: host, port: port)
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if finder.found.isEmpty {
                        HStack {
                            ProgressView()
                            Text("Looking for your PC… make sure the PC app is running and you're on the same WiFi.")
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                    ForEach(finder.found) { pc in
                        pcRow(pc)
                    }
                    if let manual = manualTarget {
                        pcRow(manual, label: "Typed address: \(manual.host):\(manual.port)")
                    }
                } header: {
                    Text("Send to")
                } footer: {
                    if !pingResult.isEmpty { Text(pingResult) }
                }

                Section("Can't find it? Type the PC's address") {
                    TextField("e.g. 192.168.1.20", text: $manualHost)
                        .keyboardType(.decimalPad)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("Port", text: $manualPort)
                        .keyboardType(.numberPad)
                }

                Section {
                    Toggle("Send originals (HEIC)", isOn: $sendOriginals)
                } footer: {
                    Text(sendOriginals
                         ? "Full quality, exactly as stored on the iPhone. Windows may need the free HEIF extension to open HEIC files."
                         : "iOS converts to JPEG / H.264 first. Opens anywhere, slightly larger and slower.")
                }

                Section {
                    Button {
                        showPicker = true
                    } label: {
                        Label("Choose photos and send", systemImage: "photo.on.rectangle.angled")
                            .frame(maxWidth: .infinity)
                    }
                    .disabled(selected == nil || uploader.isRunning)

                    if uploader.isRunning {
                        ProgressView(value: Double(uploader.done), total: Double(max(uploader.total, 1))) {
                            Text("\(uploader.done) of \(uploader.total)")
                        }
                    }
                    if !uploader.lastMessage.isEmpty {
                        Text(uploader.lastMessage).font(.footnote)
                    }
                }
            }
            .navigationTitle("PhotoDrop")
            .toolbar {
                Button { finder.start() } label: { Image(systemName: "arrow.clockwise") }
            }
            .sheet(isPresented: $showPicker) {
                PhotoPicker(sendOriginals: sendOriginals) { files in
                    guard let target = selected else { return }
                    Task {
                        // Keep the app alive briefly if the user switches away mid-transfer.
                        let bg = UIApplication.shared.beginBackgroundTask()
                        UIApplication.shared.isIdleTimerDisabled = true
                        await uploader.send(files, to: target)
                        UIApplication.shared.isIdleTimerDisabled = false
                        UIApplication.shared.endBackgroundTask(bg)
                    }
                }
                .ignoresSafeArea()
            }
            .onAppear { finder.start() }
            .onDisappear { finder.stop() }
        }
    }

    @ViewBuilder
    private func pcRow(_ pc: PCTarget, label: String? = nil) -> some View {
        Button {
            selected = pc
            pingResult = "Checking \(pc.host)…"
            Task {
                if let name = await uploader.ping(pc) {
                    pingResult = "Connected to \(name)."
                } else {
                    pingResult = "Couldn't reach \(pc.host):\(pc.port). Is the PC app running, and is it allowed through the firewall?"
                }
            }
        } label: {
            HStack {
                Image(systemName: "desktopcomputer")
                Text(label ?? pc.name)
                Spacer()
                if selected == pc { Image(systemName: "checkmark").foregroundStyle(.tint) }
            }
        }
        .foregroundStyle(.primary)
    }
}
