//
//  VariableList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// Any other variable of the environment every build runs in: a row for
/// each, and a button for one more.
@View
struct VariableList {
    let workbench: Workbench

    var body: some View {
        let workbench = self.workbench
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Other variables", detail: detail)
            Text("Set for every build, on every platform, like USE_GSTREAMER or FORCE_REBUILD.")
                .font(Theme.detail)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
            ForEach(workbench.variables) { variable in
                VariableRowView(workbench: workbench, variable: variable)
                    .background(Theme.card)
                    .cornerRadius(Theme.corner)
            }
            Button(action: { workbench.addVariable() }) {
                Text("Add a variable")
                    .bold()
                    .padding(.horizontal, Theme.rowPad)
                    .frame(minHeight: 36)
            }
        }
    }

    private var detail: String {
        let count = workbench.variables.count { !$0.name.trimmingCharacters(in: .whitespaces).isEmpty }
        return count == 0 ? "" : "\(count) set"
    }
}
