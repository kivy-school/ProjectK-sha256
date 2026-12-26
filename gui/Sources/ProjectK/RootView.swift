//
//  RootView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The app: the patches to pick from, and over them the build once one is
/// started.
@View
struct RootView {
    @State private var workbench = Workbench()
    @State private var path: [Screen] = []

    var body: some View {
        let workbench = self.workbench
        NavigationStack(path: $path) {
            PatchScreen(workbench: workbench, showBuild: showBuild)
                .navigationDestination(for: Screen.self) { _ in
                    BuildScreen(workbench: workbench)
                }
        }
        .font(Theme.body)
        .tint(Theme.accent)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.page)
        .task { await workbench.load() }
    }

    private func showBuild() {
        path = [.build]
    }
}
