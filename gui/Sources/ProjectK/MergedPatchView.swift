//
//  MergedPatchView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What the picks come to: the enabled patches as the one patch they are
/// merged into, by the files of Kivy it changes, the button that exports
/// it, and what each chosen platform is built with.
@View
struct MergedPatchView {
    let workbench: Workbench

    var body: some View {
        let files = workbench.mergedFiles
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Summary", detail: detail)
                .frame(minHeight: Theme.titleRow)
            if files.isEmpty {
                // A patch can change how Kivy is built and none of its files.
                Text(workbench.enabledPatches.isEmpty ? "No patch enabled." : "No file of Kivy is patched.")
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(files) { file in
                        MergedFileRow(file: file)
                    }
                }
                .padding(.vertical, 6)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Theme.card)
                .cornerRadius(Theme.corner)
            }
            // A patch that changes only the build is exported as well.
            if !workbench.enabledPatches.isEmpty {
                PatchExportView(workbench: workbench)
            }
            ForEach(workbench.platformBuilds) { build in
                PlatformBuildView(build: build)
            }
        }
    }

    private var detail: String {
        let files = workbench.mergedFiles.count
        return files == 0 ? "" : "\(files) \(files == 1 ? "file" : "files") patched"
    }
}
