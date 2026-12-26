//
//  MainTabs.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What is beside the side bar: the patches to enable and the settings of
/// every build, each a tab. The selection is the workbench's page, so
/// anything else that writes it goes to that tab as the bar does.
@View
struct MainTabs {
    @Bindable var workbench: Workbench

    var body: some View {
        TabView(selection: $workbench.page) {
            Tab(value: Page.patches) {
                PatchScreen(workbench: workbench)
            } label: {
                Text("Patches")
            }
            Tab(value: Page.settings) {
                SettingsScreen(workbench: workbench)
            } label: {
                Text("Settings")
            }
        }
    }
}
