//
//  VariableRowView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One variable of the environment: its name, its value, and a button that
/// takes it away.
@View
struct VariableRowView {
    let workbench: Workbench
    let variable: VariableRow

    var body: some View {
        let workbench = self.workbench
        let id = variable.id
        // Read from the model each time: what a field holds while it is
        // typed in is what was typed last, not what this row was made with.
        let name = Binding(
            get: { workbench.variable(id)?.name ?? "" }, set: { workbench.setVariable(id, name: $0) })
        let value = Binding(
            get: { workbench.variable(id)?.value ?? "" }, set: { workbench.setVariable(id, value: $0) })
        HStack(spacing: 8) {
            TextField("NAME", text: name)
                .textFieldStyle(.roundedBorder)
                .font(Theme.mono)
                .frame(width: 220)
            Text("=")
                .font(Theme.mono)
                .foregroundStyle(.secondary)
            TextField("value", text: value)
                .textFieldStyle(.roundedBorder)
                .font(Theme.mono)
                .frame(maxWidth: .infinity)
            Button(action: { workbench.removeVariable(id) }) {
                Text("Remove")
                    .frame(minWidth: 44, minHeight: 28)
            }
            .tint(Theme.bad)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: Theme.row, alignment: .leading)
    }
}
