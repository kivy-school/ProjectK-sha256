//
//  BuildScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The screen a build is followed on: where it is, what it prints, and the
/// wheels it leaves in the wheelhouse.
@View
struct BuildScreen {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.pad) {
            if let build = workbench.build {
                BuildHeader(build: build, wheelhouse: workbench.wheelhouseInProject, cancel: cancel)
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

    private func cancel() {
        let workbench = self.workbench
        Task { await workbench.cancelBuild() }
    }
}
