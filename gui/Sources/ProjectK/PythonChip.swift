//
//  PythonChip.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct PythonChip {
    let workbench: Workbench
    /// As cibuildwheel names it, like `cp313`.
    let tag: String

    var body: some View {
        let workbench = self.workbench
        let tag = self.tag
        let isOn = Binding(
            get: { workbench.chosenPythons.contains(tag) },
            set: { workbench.setPython(tag, chosen: $0) }
        )
        Toggle(isOn: isOn) {
            Text(version)
                .fixedSize()
                .frame(maxWidth: .infinity, minHeight: 30)
        }
        .toggleStyle(.button)
    }

    /// `cp313` as people say it: 3.13.
    private var version: String {
        let digits = tag.drop { !$0.isNumber }
        guard let major = digits.first else { return tag }
        return "\(major).\(digits.dropFirst())"
    }
}
