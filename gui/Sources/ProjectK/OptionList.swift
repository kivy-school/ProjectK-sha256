//
//  OptionList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The settings that have a name of their own, each a card.
@View
struct OptionList {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Environment of every build", detail: "kept in .projectk of the project")
            if workbench.options.isEmpty {
                Text(workbench.isLoaded ? "There is nothing to set." : "…")
                    .foregroundStyle(.secondary)
            }
            ForEach(workbench.options) { option in
                OptionRow(workbench: workbench, option: option)
                    .background(Theme.card)
                    .cornerRadius(Theme.corner)
            }
        }
    }
}
