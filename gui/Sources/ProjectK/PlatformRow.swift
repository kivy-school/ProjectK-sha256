//
//  PlatformRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct PlatformRow {
    let workbench: Workbench
    let platform: PlatformInfo

    var body: some View {
        let workbench = self.workbench
        let name = platform.name
        let isOn = Binding(
            get: { workbench.chosenPlatforms.contains(name) },
            set: { workbench.setPlatform(name, chosen: $0) }
        )
        HStack(spacing: 8) {
            Toggle(platform.title, isOn: isOn)
                .toggleStyle(BoxToggleStyle())
                .disabled(!platform.available)
            Spacer()
            Text(note)
                .font(Theme.detail)
                .foregroundStyle(.tertiary)
        }
        .frame(minHeight: 30)
    }

    /// What stands in the way of a build for it, or what it takes.
    private var note: String {
        if !platform.available {
            "not on this machine"
        } else if platform.needs.isEmpty {
            ""
        } else {
            "needs \(platform.needs)"
        }
    }
}
