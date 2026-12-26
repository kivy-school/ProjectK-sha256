//
//  BuildBar.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The foot of the side bar: the button that starts a build and goes to its
/// screen, or cancels the one that runs, and what a build would be made of.
@View
struct BuildBar {
    let workbench: Workbench
    /// Pushes the build's screen.
    let showBuild: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let build = workbench.build {
                // The way back to a build that was left for the patches.
                Button(action: showBuild) {
                    HStack(spacing: 8) {
                        Circle()
                            .fill(Theme.color(of: build.status))
                            .frame(width: 9, height: 9)
                        Text("Build \(build.number): \(Theme.word(for: build.status).lowercased())")
                        Spacer()
                        Text("›")
                            .foregroundStyle(.secondary)
                    }
                    .frame(maxWidth: .infinity, minHeight: 36)
                }
            }
            if workbench.isBuilding {
                ActionButton(title: "Cancel build", color: Theme.bad, action: cancel)
            } else {
                ActionButton(title: "Build wheels", color: Theme.accent, action: build)
                    .disabled(!workbench.canBuild)
            }
            Text(workbench.blocker ?? summary)
                .font(Theme.detail)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
                .lineLimit(2, reservesSpace: true)
        }
    }

    /// What a press of the button builds, in a line.
    private var summary: String {
        let count = workbench.enabledPatches.count
        let patched = count == 0 ? "as released" : "with \(count) \(count == 1 ? "patch" : "patches")"
        return "Kivy \(workbench.version) \(patched), into \(workbench.wheelhouseInProject)"
    }

    private func build() {
        let workbench = self.workbench
        let showBuild = self.showBuild
        Task {
            if await workbench.startBuild() {
                showBuild()
            }
        }
    }

    private func cancel() {
        let workbench = self.workbench
        Task { await workbench.cancelBuild() }
    }
}
