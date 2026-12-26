//
//  MergedPatchView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The enabled patches as the one patch they are merged into: the files of
/// Kivy it changes, and what it adds to how Kivy is built.
@View
struct MergedPatchView {
    let workbench: Workbench

    var body: some View {
        let files = workbench.mergedFiles
        let settings = workbench.mergedSettings
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Merged patch", detail: detail)
            if files.isEmpty && settings.isEmpty {
                Text("No patch is enabled: Kivy \(workbench.version) is built as it was released.")
                    .foregroundStyle(.secondary)
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(files) { file in
                        MergedFileRow(file: file)
                    }
                    ForEach(settings) { setting in
                        BuildSettingRow(setting: setting)
                    }
                }
                .padding(.vertical, 6)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Theme.card)
                .cornerRadius(Theme.corner)
            }
        }
    }

    private var detail: String {
        let files = workbench.mergedFiles.count
        let settings = workbench.mergedSettings.count
        guard files + settings > 0 else { return "" }
        return "\(files) \(files == 1 ? "file" : "files") of Kivy \(workbench.version), "
            + "\(settings) build \(settings == 1 ? "setting" : "settings")"
    }
}
