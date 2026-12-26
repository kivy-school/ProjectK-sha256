//
//  ActionBar.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The bar under the patches: what a build would be made of, and the button
/// that starts it and goes to its screen.
@View
struct ActionBar {
    let workbench: Workbench
    /// Pushes the build's screen.
    let showBuild: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            Divider()
            HStack(spacing: Theme.pad) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(headline)
                        .bold()
                        .lineLimit(1)
                    Text(workbench.blocker ?? target)
                        .font(Theme.detail)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Spacer()
                if let build = workbench.build, !build.isRunning {
                    Button(action: showBuild) {
                        Text("Build \(build.number): \(Theme.word(for: build.status).lowercased())")
                            .frame(minHeight: Theme.row)
                    }
                }
                if workbench.isBuilding {
                    ActionButton(title: "Show the running build", color: Theme.accent, action: showBuild)
                } else {
                    ActionButton(title: "Build wheels", color: Theme.accent, action: build)
                        .disabled(!workbench.canBuild)
                }
            }
            .padding(.horizontal, Theme.pad)
            .padding(.vertical, 12)
        }
        .background(.secondaryBackground)
    }

    /// What is built, in a line.
    private var headline: String {
        guard !workbench.version.isEmpty else { return "ProjectK" }
        let count = workbench.enabledPatches.count
        let patched = count == 0 ? "as released" : "with \(count) \(count == 1 ? "patch" : "patches")"
        return "Kivy \(workbench.version) \(patched)"
    }

    /// What it is built for, and where the wheels go.
    private var target: String {
        let platforms = workbench.platforms.filter { workbench.chosenPlatforms.contains($0.name) }.map(\.title)
        let pythons = workbench.pythons.filter(workbench.chosenPythons.contains)
        return "\(platforms.joined(separator: ", ")) · \(pythons.joined(separator: ", ")) · into \(workbench.wheelhouseInProject)"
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
}
