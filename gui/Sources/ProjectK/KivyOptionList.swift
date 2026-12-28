//
//  KivyOptionList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The parts of Kivy that are in every build or not, a row for each in one
/// card.
@View
struct KivyOptionList {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Kivy", detail: "what is in a build")
            VStack(alignment: .leading, spacing: 0) {
                ForEach(workbench.switches) { option in
                    SwitchRow(workbench: workbench, option: option)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.card)
            .cornerRadius(Theme.corner)
        }
    }
}
