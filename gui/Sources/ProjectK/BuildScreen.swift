//
//  BuildScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The screen a build is followed on: where it is, what it was asked to
/// build, what it prints, and the wheels it leaves in the wheelhouse.
@View
struct BuildScreen {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.pad) {
            if let build = workbench.build {
                VStack(alignment: .leading, spacing: 6) {
                    BuildStatusLine(build: build)
                    Text(order(of: build))
                        .font(Theme.detail)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                }
                BuildLog(lines: build.lines)
                WheelsView(wheelhouse: workbench.wheelhouseInProject, wheels: workbench.wheels, built: build.wheels)
            } else {
                Text("Nothing was built yet.")
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            }
        }
        .padding(Theme.pad)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .navigationTitle("Build")
    }

    /// What it was asked to build.
    private func order(of build: BuildRun) -> String {
        guard let order = build.order else { return "Build \(build.number)" }
        let patches = order.patches.isEmpty ? "as it is" : "with \(order.patches.joined(separator: ", "))"
        let target = "\(order.platforms.joined(separator: ", ")) · \(order.pythons.joined(separator: ", "))"
        return "Build \(build.number): \(order.source.label) \(patches) · \(target)"
    }
}
