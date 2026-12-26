//
//  PatchGroupLabel.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What a group of patches says of itself: a checkbox for all that is under
/// it, what it is, and how much of it is enabled.
@View
struct PatchGroupLabel {
    let workbench: Workbench
    let group: PatchNode

    var body: some View {
        let workbench = self.workbench
        let group = self.group
        let offered = workbench.offeredCount(in: group)
        let isOn = Binding(
            get: { workbench.isEnabled(group) },
            set: { workbench.setPatches(group.name, enabled: $0) }
        )
        HStack(spacing: Theme.gap) {
            Toggle(isOn: isOn)
                .toggleStyle(.checkbox)
                .disabled(offered == 0)
            VStack(alignment: .leading, spacing: 2) {
                Text(group.title)
                    .bold()
                if !group.description.isEmpty {
                    Text(group.description)
                        .font(Theme.detail)
                        .foregroundStyle(.secondary)
                }
            }
            Spacer()
            Text(offered == 0 ? "none for Kivy \(workbench.version)" : "\(workbench.enabledCount(in: group)) of \(offered)")
                .font(Theme.detail)
                .foregroundStyle(.secondary)
        }
    }
}
