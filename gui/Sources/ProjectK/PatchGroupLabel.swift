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
        let enabled = workbench.enabledCount(in: group)
        let isOn = workbench.isEnabled(group)
        HStack(spacing: 6) {
            // All of the group on, or all of it off. The row around it opens
            // and closes the group; a press here does not reach it.
            CheckBox(isOn: isOn, isMixed: enabled > 0 && !isOn)
                .opacity(offered == 0 ? 0.4 : 1)
                .contentShape(Rectangle())
                .onTapGesture {
                    if offered > 0 {
                        workbench.setPatches(group.name, enabled: !isOn)
                    }
                }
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
            Text(offered == 0 ? "none for Kivy \(workbench.version)" : "\(enabled) of \(offered)")
                .font(Theme.detail)
                .foregroundStyle(.secondary)
        }
    }
}
