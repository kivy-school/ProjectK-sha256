//
//  ReleasePicker.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct ReleasePicker {
    let workbench: Workbench

    var body: some View {
        let workbench = self.workbench
        let version = Binding(get: { workbench.version }, set: { workbench.pick(version: $0) })
        let count = workbench.versions.count
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Kivy release", detail: count == 0 ? "" : "\(count) releases on PyPI")
            if workbench.versions.isEmpty {
                Text(workbench.isLoaded ? "No release could be listed." : "Asking PyPI…")
                    .foregroundStyle(.secondary)
            } else {
                Picker(selection: version) {
                    ForEach(workbench.versions, id: \.self) { version in
                        Text("Kivy \(version)").tag(version)
                    }
                }
                .pickerStyle(.menu)
            }
        }
    }
}
