//
//  RootView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The app: the side bar with what to build, and beside it the tabs of the
/// patches and the settings, with the build pushed over them once one is
/// started.
@View
struct RootView {
    @State private var workbench = Workbench()
    @State private var path: [Screen] = []

    var body: some View {
        let workbench = self.workbench
        VStack(spacing: 0) {
            if let problem = workbench.problem {
                ProblemBanner(message: problem, dismiss: workbench.dismissProblem)
            }
            GeometryReader { window in
                HStack(spacing: 0) {
                    SideBar(workbench: workbench, showBuild: showBuild)
                        .frame(width: Theme.sideBarWidth(in: window.size.width))
                        .frame(maxHeight: .infinity)
                        .background(Theme.panel)
                    Divider()
                    NavigationStack(path: $path) {
                        MainTabs(workbench: workbench)
                            .navigationDestination(for: Screen.self) { _ in
                                BuildScreen(workbench: workbench)
                            }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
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
