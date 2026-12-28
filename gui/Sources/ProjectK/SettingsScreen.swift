//
//  SettingsScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What is set for every build: the parts of Kivy that are in it, the
/// options that have a name of their own, like where the Android SDK is,
/// and any other variable of the environment the builds run in.
@View
struct SettingsScreen {
    let workbench: Workbench

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Theme.pad) {
                if let problem = workbench.settingsProblem {
                    Text("Not kept: \(problem)")
                        .font(Theme.detail)
                        .foregroundStyle(Theme.bad)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                if !workbench.switches.isEmpty {
                    KivyOptionList(workbench: workbench)
                }
                OptionList(workbench: workbench)
                VariableList(workbench: workbench)
            }
            .padding(Theme.pad)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
