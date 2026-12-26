//
//  PatchScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The first screen: the release of Kivy, the tree of patches to enable for
/// it and what to build for, with the bar that starts the build under them.
@View
struct PatchScreen {
    let workbench: Workbench
    /// Pushes the build's screen.
    let showBuild: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            if let problem = workbench.problem {
                ProblemBanner(message: problem, dismiss: workbench.dismissProblem)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 28) {
                    ReleasePicker(workbench: workbench)
                    PatchTree(workbench: workbench)
                    MergedPatchView(workbench: workbench)
                    TargetPicker(workbench: workbench)
                }
                .padding(Theme.pad)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            ActionBar(workbench: workbench, showBuild: showBuild)
        }
        .navigationTitle("ProjectK")
    }
}
