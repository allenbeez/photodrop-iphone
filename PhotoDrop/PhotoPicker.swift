import SwiftUI
import PhotosUI
import UniformTypeIdentifiers

/// One picked photo or video, copied to a temp file so we can upload it later.
struct PickedFile: Identifiable {
    let id = UUID()
    let url: URL
    let filename: String
    let contentType: String
}

/// The system photo picker. No Photos permission is needed: the user chooses exactly what to share.
struct PhotoPicker: UIViewControllerRepresentable {
    /// true = send the original file (HEIC stays HEIC). false = ask iOS for a compatible JPEG / H.264 copy.
    let sendOriginals: Bool
    let onPicked: ([PickedFile]) -> Void
    @Environment(\.dismiss) private var dismiss

    func makeUIViewController(context: Context) -> PHPickerViewController {
        var config = PHPickerConfiguration()
        config.selectionLimit = 0                       // 0 = no limit
        config.filter = .any(of: [.images, .videos])
        config.preferredAssetRepresentationMode = sendOriginals ? .current : .compatible
        let picker = PHPickerViewController(configuration: config)
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ vc: PHPickerViewController, context: Context) {}

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    final class Coordinator: NSObject, PHPickerViewControllerDelegate {
        let parent: PhotoPicker
        init(_ parent: PhotoPicker) { self.parent = parent }

        func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
            parent.dismiss()
            guard !results.isEmpty else { return }
            let group = DispatchGroup()
            var files: [Int: PickedFile] = [:]
            let lock = NSLock()

            for (index, result) in results.enumerated() {
                let provider = result.itemProvider
                // Prefer a movie if it is one, otherwise the image type iOS offers first (HEIC, JPEG, PNG...).
                let typeId = provider.registeredTypeIdentifiers.first {
                    UTType($0)?.conforms(to: .movie) == true
                } ?? provider.registeredTypeIdentifiers.first {
                    UTType($0)?.conforms(to: .image) == true
                }
                guard let typeId else { continue }

                group.enter()
                provider.loadFileRepresentation(forTypeIdentifier: typeId) { tempURL, _ in
                    defer { group.leave() }
                    guard let tempURL else { return }
                    // iOS deletes tempURL when this block returns, so copy it somewhere we own.
                    let ext = tempURL.pathExtension.isEmpty
                        ? (UTType(typeId)?.preferredFilenameExtension ?? "dat")
                        : tempURL.pathExtension
                    let base = provider.suggestedName ?? "IMG_\(index + 1)"
                    let filename = base.hasSuffix(".\(ext)") ? base : "\(base).\(ext)"
                    let dest = FileManager.default.temporaryDirectory
                        .appendingPathComponent(UUID().uuidString)
                        .appendingPathExtension(ext)
                    do {
                        try FileManager.default.copyItem(at: tempURL, to: dest)
                        let mime = UTType(filenameExtension: ext)?.preferredMIMEType ?? "application/octet-stream"
                        lock.lock(); files[index] = PickedFile(url: dest, filename: filename, contentType: mime); lock.unlock()
                    } catch {
                        print("Copy failed: \(error)")
                    }
                }
            }
            group.notify(queue: .main) {
                self.parent.onPicked(files.keys.sorted().compactMap { files[$0] })
            }
        }
    }
}
