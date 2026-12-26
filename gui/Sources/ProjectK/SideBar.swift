//
//  SideBar.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What is built and for what: the release of Kivy, the platforms and the
/// Pythons, what the enabled patches come to, and the button that builds.
@View
struct SideBar {
    let workbench: Workbench
    /// Pushes the build's screen.
    let showBuild: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("ProjectK")
                            .font(Theme.title)
                        Text(workbench.project)
                            .font(Theme.detail)
                            .foregroundStyle(.secondary)
                            .lineLimit(2)
                    }
                    ReleasePicker(workbench: workbench)
                    PlatformList(workbench: workbench)
                    PythonList(workbench: workbench)
                    MergedPatchView(workbench: workbench)
                }
                .padding(Theme.pad)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            Divider()
            BuildBar(workbench: workbench, showBuild: showBuild)
                .padding(Theme.pad)
        }
    }
}
