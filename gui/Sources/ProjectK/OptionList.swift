//
//  OptionList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The settings that have a name of their own and a value that is typed,
/// each a card.
@View
struct OptionList {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Environment")
            if workbench.typedOptions.isEmpty {
                Text(workbench.isLoaded ? "Nothing to set." : "…")
                    .foregroundStyle(.secondary)
            }
            ForEach(workbench.typedOptions) { option in
                OptionRow(workbench: workbench, option: option)
                    .background(Theme.card)
                    .cornerRadius(Theme.corner)
            }
        }
    }
}
