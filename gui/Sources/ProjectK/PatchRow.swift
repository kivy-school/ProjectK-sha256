//
//  PatchRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One patch: a checkbox that enables it for the picked release, if it is
/// for that release.
@View
struct PatchRow {
    let workbench: Workbench
    let patch: PatchNode

    var body: some View {
        let workbench = self.workbench
        let name = patch.name
        let offered = workbench.isOffered(patch)
        let isOn = Binding(
            get: { workbench.enabledPatches.contains(name) },
            set: { workbench.setPatches(name, enabled: $0) }
        )
        HStack(spacing: Theme.gap) {
            Toggle(isOn: isOn) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(patch.title)
                    if !patch.description.isEmpty {
                        Text(patch.description)
                            .font(Theme.detail)
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .toggleStyle(BoxToggleStyle())
            .disabled(!offered)
            Spacer()
            Text(offered ? "Kivy \(patch.kivy)" : "not for Kivy \(workbench.version): \(patch.kivy)")
                .font(Theme.detail)
                .foregroundStyle(offered ? AnyShapeStyle(.tertiary) : AnyShapeStyle(Theme.bad))
                .lineLimit(1)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: Theme.row, alignment: .leading)
    }
}
