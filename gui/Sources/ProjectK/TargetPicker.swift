//
//  TargetPicker.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What the wheels are built for: the platforms and the Pythons.
@View
struct TargetPicker {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Build for", detail: "cibuildwheel")
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 210), spacing: Theme.gap)], alignment: .leading, spacing: Theme.gap) {
                ForEach(workbench.platforms) { platform in
                    PlatformCell(workbench: workbench, platform: platform)
                }
            }
            HStack(spacing: Theme.gap) {
                Text("Python")
                    .foregroundStyle(.secondary)
                ForEach(workbench.pythons, id: \.self) { tag in
                    PythonChip(workbench: workbench, tag: tag)
                }
                Spacer()
            }
            .padding(.top, 4)
        }
    }
}
