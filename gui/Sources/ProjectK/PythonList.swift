//
//  PythonList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct PythonList {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Python")
            HStack(spacing: 6) {
                ForEach(workbench.pythons, id: \.self) { tag in
                    PythonChip(workbench: workbench, tag: tag)
                }
            }
            .frame(maxWidth: .infinity)
        }
    }
}
