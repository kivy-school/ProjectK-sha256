//
//  PlatformCell.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct PlatformCell {
    let workbench: Workbench
    let platform: PlatformInfo

    var body: some View {
        let workbench = self.workbench
        let name = platform.name
        let isOn = Binding(
            get: { workbench.chosenPlatforms.contains(name) },
            set: { workbench.setPlatform(name, chosen: $0) }
        )
        Toggle(isOn: isOn) {
            VStack(alignment: .leading, spacing: 2) {
                Text(platform.title)
                Text(note)
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
            }
        }
        .toggleStyle(.checkbox)
        .disabled(!platform.available)
        .padding(.horizontal, Theme.rowPad)
        .frame(maxWidth: .infinity, minHeight: 52, alignment: .leading)
        .background(Theme.card)
        .cornerRadius(Theme.corner)
    }

    /// What stands in the way of a build for it, or what it takes.
    private var note: String {
        if !platform.available {
            "not on this machine"
        } else if platform.needs.isEmpty {
            "built on this machine"
        } else {
            "needs \(platform.needs)"
        }
    }
}
