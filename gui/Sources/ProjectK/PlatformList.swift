//
//  PlatformList.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct PlatformList {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            SectionTitle(title: "Platforms", detail: "cibuildwheel")
                .padding(.bottom, 4)
            ForEach(workbench.platforms) { platform in
                PlatformRow(workbench: workbench, platform: platform)
            }
        }
    }
}
